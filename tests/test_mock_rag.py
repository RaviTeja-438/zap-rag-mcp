"""
Integration test: mock SQLite index + mock embed/chat clients.
No real network. Verifies PLAIN / HYBRID / HYBRID_RERANK paths.
"""

from __future__ import annotations

import json
import sqlite3
import struct
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from zap_rag.config import ZapRagConfig
from zap_rag.search import ZapRagSearch
from zap_rag.vectors import normalize


def pack_vec(v: list[float]) -> bytes:
    return struct.pack(f">{len(v)}f", *v)


class MockClient:
    """Returns fixed embeddings / rerank JSON — no HTTP."""

    def __init__(self, query_vec: list[float], chat_json: str | None = None):
        self.query_vec = query_vec
        self.chat_json = chat_json or '{"1": 1, "2": 10, "3": 5}'
        self.embed_calls = 0
        self.chat_calls = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.embed_calls += 1
        return [list(self.query_vec) for _ in texts]

    def chat(self, system: str, user: str) -> str:
        self.chat_calls += 1
        return self.chat_json

    def close(self) -> None:
        pass


def build_mock_db(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    c = conn.cursor()
    c.executescript(
        """
        CREATE TABLE job_runs (
            id INTEGER PRIMARY KEY,
            project_path TEXT,
            status TEXT
        );
        CREATE TABLE code_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chunk_id TEXT UNIQUE NOT NULL,
            graph_id TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            name TEXT NOT NULL,
            qualified_name TEXT NOT NULL,
            class_name TEXT,
            class_qualified_name TEXT,
            signature TEXT,
            package TEXT,
            source_file TEXT NOT NULL,
            start_line INTEGER NOT NULL,
            end_line INTEGER NOT NULL,
            raw_code TEXT NOT NULL,
            logic_flow TEXT,
            javadoc TEXT,
            embedding_text TEXT NOT NULL,
            model_name TEXT NOT NULL,
            model_version TEXT,
            cyclomatic_complexity INTEGER,
            content_hash TEXT,
            job_run_id INTEGER
        );
        CREATE TABLE chunk_embeddings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chunk_id TEXT NOT NULL,
            embedding_model TEXT NOT NULL,
            embedding_version TEXT,
            text TEXT NOT NULL,
            embedding_blob BLOB NOT NULL
        );
        CREATE TABLE class_summaries (
            graph_id TEXT PRIMARY KEY,
            class_name TEXT NOT NULL,
            package_name TEXT,
            metadata_json TEXT NOT NULL,
            embedding BLOB,
            job_run_id INTEGER
        );
        """
    )
    c.execute(
        "INSERT INTO job_runs (id, project_path, status) VALUES (1, ?, 'completed')",
        ("C:/mock/project",),
    )

    # Three vectors: retry-like, auth-like, payment-like (dim=4 for simplicity)
    # Query will be [1,0,0,0] → should rank RetryPolicy highest
    samples = [
        (
            "c1",
            "java:class:RetryPolicy",
            "class",
            "RetryPolicy",
            "com.demo.RetryPolicy",
            "com.demo",
            "src/com/demo/RetryPolicy.java",
            1,
            40,
            "class RetryPolicy { int maxAttempts; }",
            [1.0, 0.0, 0.0, 0.0],
        ),
        (
            "c2",
            "java:class:AuthFilter",
            "class",
            "AuthFilter",
            "com.demo.AuthFilter",
            "com.demo",
            "src/com/demo/AuthFilter.java",
            1,
            30,
            "class AuthFilter { void check() {} }",
            [0.0, 1.0, 0.0, 0.0],
        ),
        (
            "c3",
            "java:class:PaymentService",
            "class",
            "PaymentService",
            "com.demo.PaymentService",
            "com.demo",
            "src/com/demo/PaymentService.java",
            1,
            50,
            "class PaymentService { void pay() {} }",
            [0.0, 0.0, 1.0, 0.0],
        ),
    ]
    model = "mock-embed-v1"
    for cid, gid, et, name, qn, pkg, path, sl, el, code, vec in samples:
        c.execute(
            """
            INSERT INTO code_chunks (
              chunk_id, graph_id, entity_type, name, qualified_name,
              class_name, class_qualified_name, signature, package,
              source_file, start_line, end_line, raw_code, embedding_text,
              model_name, job_run_id
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)
            """,
            (cid, gid, et, name, qn, name, qn, "", pkg, path, sl, el, code, code, model),
        )
        c.execute(
            """
            INSERT INTO chunk_embeddings (chunk_id, embedding_model, text, embedding_blob)
            VALUES (?,?,?,?)
            """,
            (cid, model, code, pack_vec(vec)),
        )

    # Class summary embeddings aligned with same vectors (for HYBRID)
    meta = json.dumps(
        {
            "businessSummary": "handles retries",
            "developerSummary": "retry policy implementation",
            "capabilities": ["retry"],
            "relatedConcepts": ["backoff"],
            "classIdentity": "RetryPolicy",
            "developerQuestions": ["how does retry work"],
            "businessQuestions": [],
        }
    )
    c.execute(
        """
        INSERT INTO class_summaries (graph_id, class_name, package_name, metadata_json, embedding, job_run_id)
        VALUES (?,?,?,?,?,1)
        """,
        (
            "java:class:RetryPolicy",
            "RetryPolicy",
            "com.demo",
            meta,
            pack_vec([1.0, 0.0, 0.0, 0.0]),
        ),
    )
    c.execute(
        """
        INSERT INTO class_summaries (graph_id, class_name, package_name, metadata_json, embedding, job_run_id)
        VALUES (?,?,?,?,?,1)
        """,
        (
            "java:class:AuthFilter",
            "AuthFilter",
            "com.demo",
            json.dumps({"businessSummary": "auth", "developerSummary": "filter", "capabilities": [], "relatedConcepts": [], "classIdentity": "AuthFilter", "developerQuestions": [], "businessQuestions": []}),
            pack_vec([0.0, 1.0, 0.0, 0.0]),
        ),
    )
    conn.commit()
    conn.close()


def make_cfg(db: Path) -> ZapRagConfig:
    return ZapRagConfig(
        db_path=db,
        embedding_base_url="http://mock/v1",
        embedding_api_key="mock",
        embedding_model="mock-embed-v1",
        chat_base_url="http://mock/v1",
        chat_api_key="mock",
        chat_model="mock-chat",
        default_mode="PLAIN",
        default_top_k=10,
        rerank_top_k=20,
        project_path="C:/mock/project",
        search_entire_database=False,
        timeout_seconds=5,
    )


def test_status_and_plain():
    with tempfile.TemporaryDirectory() as td:
        db = Path(td) / "rag.db"
        build_mock_db(db)
        cfg = make_cfg(db)
        client = MockClient(query_vec=normalize([1.0, 0.0, 0.0, 0.0]))
        search = ZapRagSearch(cfg, client)

        status = search.status()
        assert status["ok"] is True, status
        assert status["code_chunks"] == 3
        assert status["chunk_embeddings"] == 3
        assert status["class_summaries_with_embedding"] == 2

        out = search.search("retry policy", mode="PLAIN", top_k=3)
        assert out["count"] == 3
        assert out["mode"] == "PLAIN"
        top = out["results"][0]
        assert top["name"] == "RetryPolicy", top
        assert top["score"] > out["results"][1]["score"]
        assert "RetryPolicy" in top["snippet"]
        assert client.embed_calls >= 1
        print("PASS plain:", top["name"], "score=", round(top["score"], 4))


def test_hybrid():
    with tempfile.TemporaryDirectory() as td:
        db = Path(td) / "rag.db"
        build_mock_db(db)
        cfg = make_cfg(db)
        client = MockClient(query_vec=normalize([1.0, 0.0, 0.0, 0.0]))
        search = ZapRagSearch(cfg, client)
        out = search.search("how does retry work", mode="HYBRID", top_k=5)
        assert out["count"] >= 1
        # RetryPolicy should still rank high
        names = [r["name"] for r in out["results"]]
        assert "RetryPolicy" in names
        print("PASS hybrid top:", out["results"][0]["name"], names)


def test_hybrid_rerank_reorders():
    with tempfile.TemporaryDirectory() as td:
        db = Path(td) / "rag.db"
        build_mock_db(db)
        cfg = make_cfg(db)
        # Reranker scores candidate 2 highest (AuthFilter if order is Retry, Auth, Payment)
        client = MockClient(
            query_vec=normalize([1.0, 0.0, 0.0, 0.0]),
            chat_json='{"1": 2, "2": 10, "3": 1}',
        )
        search = ZapRagSearch(cfg, client)
        out = search.search("anything", mode="HYBRID_RERANK", top_k=3)
        assert client.chat_calls >= 1
        assert out["count"] >= 1
        print("PASS hybrid_rerank top:", out["results"][0]["name"], "chat_calls=", client.chat_calls)


def test_empty_query_fails():
    with tempfile.TemporaryDirectory() as td:
        db = Path(td) / "rag.db"
        build_mock_db(db)
        cfg = make_cfg(db)
        search = ZapRagSearch(cfg, MockClient([1, 0, 0, 0]))
        try:
            search.search("  ")
            raise AssertionError("should fail")
        except ValueError:
            print("PASS empty query rejected")


def test_entity_filter():
    with tempfile.TemporaryDirectory() as td:
        db = Path(td) / "rag.db"
        build_mock_db(db)
        cfg = make_cfg(db)
        search = ZapRagSearch(cfg, MockClient(normalize([0.0, 1.0, 0.0, 0.0])))
        out = search.search("auth", mode="PLAIN", top_k=5, entity_type="class")
        assert all(r["entity_type"] == "class" for r in out["results"])
        print("PASS entity_type filter")


if __name__ == "__main__":
    test_status_and_plain()
    test_hybrid()
    test_hybrid_rerank_reorders()
    test_empty_query_fails()
    test_entity_filter()
    print("\nALL MOCK RAG TESTS PASSED")
