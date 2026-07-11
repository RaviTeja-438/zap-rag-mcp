"""PLAIN / HYBRID / HYBRID_RERANK retrieval against ZAP SQLite (plugin-compatible)."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, asdict
from typing import Any

from .config import ZapRagConfig
from .http_client import OpenAiCompatibleClient
from .vectors import cosine, deserialize_floats, normalize


@dataclass
class SearchHit:
    rank: int
    score: float
    mode: str
    entity_type: str
    name: str
    qualified_name: str
    class_name: str | None
    class_qualified_name: str | None
    package: str | None
    source_file: str
    start_line: int
    end_line: int
    snippet: str
    graph_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ZapRagSearch:
    MODES = ("PLAIN", "HYBRID", "HYBRID_RERANK")

    def __init__(self, cfg: ZapRagConfig, client: OpenAiCompatibleClient | None = None) -> None:
        self.cfg = cfg
        self.client = client or OpenAiCompatibleClient(cfg)
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def status(self) -> dict[str, Any]:
        if not self.cfg.db_path.is_file():
            return {
                "ok": False,
                "db_path": str(self.cfg.db_path),
                "error": "database file not found",
            }
        conn = sqlite3.connect(str(self.cfg.db_path))
        try:
            chunks = conn.execute("SELECT COUNT(*) FROM code_chunks").fetchone()[0]
            embeds = conn.execute("SELECT COUNT(*) FROM chunk_embeddings").fetchone()[0]
            summaries = conn.execute(
                "SELECT COUNT(*) FROM class_summaries WHERE embedding IS NOT NULL"
            ).fetchone()[0]
            models = [
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT embedding_model FROM chunk_embeddings"
                ).fetchall()
            ]
            return {
                "ok": True,
                "db_path": str(self.cfg.db_path),
                "code_chunks": chunks,
                "chunk_embeddings": embeds,
                "class_summaries_with_embedding": summaries,
                "embedding_models_in_db": models,
                "configured_embedding_model": self.cfg.embedding_model,
                "default_mode": self.cfg.default_mode,
                "modes": list(self.MODES),
                "project_path": self.cfg.project_path,
                "search_entire_database": self.cfg.search_entire_database,
            }
        finally:
            conn.close()

    def search(
        self,
        query: str,
        mode: str | None = None,
        top_k: int | None = None,
        entity_type: str | None = None,
        project_path: str | None = None,
    ) -> dict[str, Any]:
        q = (query or "").strip()
        if not q:
            raise ValueError("query is required")

        mode_u = (mode or self.cfg.default_mode or "PLAIN").upper().strip()
        if mode_u not in self.MODES:
            raise ValueError(f"mode must be one of {self.MODES}, got {mode}")

        k = top_k if top_k is not None else self.cfg.default_top_k
        k = max(1, min(50, int(k)))

        # Resolve project scope
        if self.cfg.search_entire_database:
            effective_project = None
        else:
            effective_project = project_path or self.cfg.project_path

        et = (entity_type or "").strip().lower() or None
        if et == "all":
            et = None
        if et and et not in ("class", "method"):
            raise ValueError("entity_type must be class, method, or ALL")

        # Embed query once
        qvec = normalize(self.client.embed([q])[0])

        candidate_pool = max(k * 2, k)
        warnings: list[str] = []

        if mode_u in ("HYBRID", "HYBRID_RERANK"):
            hits, degraded = self._hybrid(qvec, candidate_pool, et, effective_project)
            if degraded:
                warnings.append(
                    "HYBRID requested but no class summary embeddings found; used PLAIN cosine."
                )
                mode_u = "PLAIN" if not hits else mode_u
                if not hits:
                    hits = self._plain(qvec, candidate_pool, et, effective_project)
        else:
            hits = self._plain(qvec, candidate_pool, et, effective_project)

        if mode_u == "HYBRID_RERANK" and hits:
            if not self.cfg.chat_api_key or self.cfg.chat_api_key.strip() == "":
                warnings.append("HYBRID_RERANK needs ZAP_CHAT_API_KEY; returned hybrid order.")
            else:
                n = min(self.cfg.rerank_top_k, len(hits))
                hits = self._rerank(q, hits[:n])

        hits = hits[:k]
        for i, h in enumerate(hits, start=1):
            h.rank = i
            h.mode = mode_u

        return {
            "query": q,
            "mode": mode_u,
            "top_k": k,
            "entity_type": et,
            "project_path": effective_project,
            "count": len(hits),
            "warnings": warnings,
            "results": [h.to_dict() for h in hits],
        }

    # ── PLAIN ──────────────────────────────────────────────────────────

    def _plain(
        self,
        qvec: list[float],
        top_k: int,
        entity_type: str | None,
        project_path: str | None,
    ) -> list[SearchHit]:
        rows = self._load_chunks(project_path)
        scored: list[SearchHit] = []
        for row in rows:
            if entity_type and row["entity_type"] != entity_type:
                continue
            blob = row["embedding_blob"]
            if not blob:
                continue
            vec = normalize(deserialize_floats(blob))
            score = cosine(qvec, vec)
            text = row["emb_text"] or row["raw_code"] or ""
            scored.append(
                SearchHit(
                    rank=0,
                    score=score,
                    mode="PLAIN",
                    entity_type=row["entity_type"] or "",
                    name=row["name"] or "",
                    qualified_name=row["qualified_name"] or "",
                    class_name=row["class_name"],
                    class_qualified_name=row["class_qualified_name"],
                    package=row["package"],
                    source_file=row["source_file"] or "",
                    start_line=int(row["start_line"] or 1),
                    end_line=int(row["end_line"] or 1),
                    snippet=_clip(text, 800),
                    graph_id=row["graph_id"],
                )
            )
        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:top_k]

    # ── HYBRID ─────────────────────────────────────────────────────────

    def _hybrid(
        self,
        qvec: list[float],
        top_k: int,
        entity_type: str | None,
        project_path: str | None,
    ) -> tuple[list[SearchHit], bool]:
        summaries = self._load_summaries(project_path)
        if not summaries:
            return [], True

        scores: dict[str, float] = {}
        summary_by_gid: dict[str, dict[str, Any]] = {}
        for s in summaries:
            gid = s["graph_id"]
            summary_by_gid[gid] = s
            emb = s.get("embedding")
            if not emb:
                continue
            svec = deserialize_floats(emb)
            meta = s.get("metadata") or {}
            s_score = 0.0
            s_score += self.cfg.weight_identity * self._field_cos(qvec, svec, "classIdentity", meta)
            s_score += self.cfg.weight_business_summary * self._field_cos(
                qvec, svec, "businessSummary", meta
            )
            s_score += self.cfg.weight_developer_summary * self._field_cos(
                qvec, svec, "developerSummary", meta
            )
            s_score += self.cfg.weight_capabilities * self._field_cos(
                qvec, svec, "capabilities", meta
            )
            s_score += self.cfg.weight_related_concepts * self._field_cos(
                qvec, svec, "relatedConcepts", meta
            )
            s_score += (
                self.cfg.weight_questions
                * 0.5
                * self._field_cos(qvec, svec, "developerQuestions", meta)
            )
            s_score += (
                self.cfg.weight_questions
                * 0.5
                * self._field_cos(qvec, svec, "businessQuestions", meta)
            )
            scores[gid] = scores.get(gid, 0.0) + s_score

        chunks = self._load_chunks(project_path)
        chunk_by_gid: dict[str, dict[str, Any]] = {}
        for row in chunks:
            if entity_type and row["entity_type"] != entity_type:
                continue
            blob = row["embedding_blob"]
            if not blob:
                continue
            cvec = normalize(deserialize_floats(blob))
            code_score = self.cfg.weight_code * cosine(qvec, cvec)
            gid = row["graph_id"]
            scores[gid] = scores.get(gid, 0.0) + code_score
            # keep best chunk per graph_id for payload
            prev = chunk_by_gid.get(gid)
            if prev is None or code_score > prev.get("_code_score", -1):
                row = dict(row)
                row["_code_score"] = code_score
                chunk_by_gid[gid] = row

        ordered = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        hits: list[SearchHit] = []
        for gid, sc in ordered:
            if gid in summary_by_gid:
                s = summary_by_gid[gid]
                meta = s.get("metadata") or {}
                text = _summary_text(s["class_name"], s.get("package_name"), meta)
                chunk = chunk_by_gid.get(gid)
                hits.append(
                    SearchHit(
                        rank=0,
                        score=float(sc),
                        mode="HYBRID",
                        entity_type="class",
                        name=s["class_name"] or "",
                        qualified_name=s["class_name"] or "",
                        class_name=s["class_name"],
                        class_qualified_name=s["class_name"],
                        package=s.get("package_name"),
                        source_file=(chunk or {}).get("source_file") or "",
                        start_line=int((chunk or {}).get("start_line") or 1),
                        end_line=int((chunk or {}).get("end_line") or 1),
                        snippet=_clip(text, 800),
                        graph_id=gid,
                    )
                )
            elif gid in chunk_by_gid:
                row = chunk_by_gid[gid]
                text = row.get("emb_text") or row.get("raw_code") or ""
                hits.append(
                    SearchHit(
                        rank=0,
                        score=float(sc),
                        mode="HYBRID",
                        entity_type=row["entity_type"] or "",
                        name=row["name"] or "",
                        qualified_name=row["qualified_name"] or "",
                        class_name=row["class_name"],
                        class_qualified_name=row["class_qualified_name"],
                        package=row["package"],
                        source_file=row["source_file"] or "",
                        start_line=int(row["start_line"] or 1),
                        end_line=int(row["end_line"] or 1),
                        snippet=_clip(text, 800),
                        graph_id=gid,
                    )
                )
        return hits, False

    def _field_cos(
        self, qvec: list[float], svec: list[float], field: str, meta: dict[str, Any]
    ) -> float:
        val = meta.get(field)
        if val is None or val == "" or val == []:
            return 0.0
        boost = min(1.0, len(json.dumps(val)) / 200.0)
        return cosine(qvec, svec) * boost

    # ── RERANK ─────────────────────────────────────────────────────────

    def _rerank(self, query: str, candidates: list[SearchHit]) -> list[SearchHit]:
        if len(candidates) <= 1:
            return candidates
        system = (
            "You are a precise retrieval evaluator.\n"
            "Score each candidate from 0 to 10 for the query.\n"
            'Return ONLY JSON: {"1": 10, "2": 3, ...}. No explanation.'
        )
        parts = [f"Query: {query}\n\nCandidates:\n"]
        for i, c in enumerate(candidates, start=1):
            parts.append(
                f"### Candidate {i}\n"
                f"Type: {c.entity_type}\n"
                f"Name: {c.qualified_name}\n"
                f"Class: {c.class_qualified_name or c.class_name}\n"
                f"Text: {c.snippet[:800]}\n\n"
            )
        parts.append('Return scores as JSON: {"1": <int>, ...}')
        raw = self.client.chat(system, "".join(parts))
        scores = _parse_scores(raw, len(candidates))
        paired = list(zip(candidates, scores))
        paired.sort(key=lambda x: x[1], reverse=True)
        return [c for c, _ in paired]

    # ── DB ─────────────────────────────────────────────────────────────

    def _connect(self) -> sqlite3.Connection:
        if not self.cfg.db_path.is_file():
            raise FileNotFoundError(f"ZAP DB not found: {self.cfg.db_path}")
        conn = sqlite3.connect(str(self.cfg.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _load_chunks(self, project_path: str | None) -> list[dict[str, Any]]:
        model = self.cfg.embedding_model
        conn = self._connect()
        try:
            if project_path:
                sql = """
                    SELECT c.*, e.text AS emb_text, e.embedding_blob
                    FROM code_chunks c
                    JOIN chunk_embeddings e ON e.chunk_id = c.chunk_id
                    JOIN job_runs j ON j.id = c.job_run_id
                    WHERE e.embedding_model = ? AND j.project_path = ?
                """
                cur = conn.execute(sql, (model, project_path))
            else:
                sql = """
                    SELECT c.*, e.text AS emb_text, e.embedding_blob
                    FROM code_chunks c
                    JOIN chunk_embeddings e ON e.chunk_id = c.chunk_id
                    WHERE e.embedding_model = ?
                """
                cur = conn.execute(sql, (model,))
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def _load_summaries(self, project_path: str | None) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            if project_path:
                sql = """
                    SELECT s.* FROM class_summaries s
                    JOIN job_runs j ON j.id = s.job_run_id
                    WHERE s.embedding IS NOT NULL AND j.project_path = ?
                """
                cur = conn.execute(sql, (project_path,))
            else:
                sql = "SELECT * FROM class_summaries WHERE embedding IS NOT NULL"
                cur = conn.execute(sql)
            out: list[dict[str, Any]] = []
            for r in cur.fetchall():
                d = dict(r)
                try:
                    d["metadata"] = json.loads(d.get("metadata_json") or "{}")
                except json.JSONDecodeError:
                    d["metadata"] = {}
                out.append(d)
            return out
        finally:
            conn.close()


def _clip(text: str, n: int) -> str:
    t = text or ""
    if len(t) <= n:
        return t
    return t[:n] + "…"


def _summary_text(class_name: str | None, package: str | None, meta: dict[str, Any]) -> str:
    return (
        f"Class: {class_name}\nPackage: {package}\n"
        f"Business: {meta.get('businessSummary')}\n"
        f"Developer: {meta.get('developerSummary')}\n"
        f"Capabilities: {meta.get('capabilities')}\n"
        f"Concepts: {meta.get('relatedConcepts')}"
    )


def _parse_scores(raw: str, expected: int) -> list[int]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    result = [0] * expected
    try:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            obj = json.loads(text[start : end + 1])
            if isinstance(obj, dict):
                for k, v in obj.items():
                    idx = int(k) - 1
                    if 0 <= idx < expected:
                        result[idx] = int(v)
                return result
    except Exception:
        pass
    for m in re.finditer(r'"?(\d+)"?\s*:\s*(\d+)', text):
        idx = int(m.group(1)) - 1
        if 0 <= idx < expected:
            result[idx] = int(m.group(2))
    return result
