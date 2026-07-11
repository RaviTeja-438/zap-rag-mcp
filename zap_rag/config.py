"""Configuration from environment variables (MCP hosts inject env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name)
    if v is None or str(v).strip() == "":
        return default
    return str(v).strip()


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = _env(name)
    if raw is None:
        return default
    return raw.lower() in ("1", "true", "yes", "on")


@dataclass
class ZapRagConfig:
    """Mirrors ZAP plugin retrieval settings for standalone MCP."""

    db_path: Path
    embedding_base_url: str
    embedding_api_key: str
    embedding_model: str
    chat_base_url: str
    chat_api_key: str
    chat_model: str
    default_mode: str  # PLAIN | HYBRID | HYBRID_RERANK
    default_top_k: int
    rerank_top_k: int
    project_path: str | None
    search_entire_database: bool
    # Hybrid weights (same defaults as RagPersistentState)
    weight_business_summary: float = 0.25
    weight_developer_summary: float = 0.20
    weight_capabilities: float = 0.20
    weight_questions: float = 0.15
    weight_related_concepts: float = 0.10
    weight_code: float = 0.05
    weight_identity: float = 0.05
    timeout_seconds: int = 120

    @classmethod
    def from_env(cls) -> "ZapRagConfig":
        db = _env("ZAP_DB_PATH") or _env("CODERAG_DB_PATH")
        if not db:
            # Common Windows IntelliJ plugin config default pattern
            home = Path.home()
            candidates = [
                home / ".ZAP" / "rag.db",
                home / "ZAP" / "rag.db",
                Path(os.environ.get("APPDATA", "")) / "JetBrains" / "ZAP" / "rag.db",
            ]
            for c in candidates:
                if c.is_file():
                    db = str(c)
                    break
        if not db:
            raise RuntimeError(
                "ZAP_DB_PATH is required (path to ZAP SQLite rag.db from the IntelliJ plugin)."
            )

        emb_base = _env("ZAP_EMBEDDING_BASE_URL") or _env("OPENAI_BASE_URL") or "http://127.0.0.1:8000/v1"
        chat_base = _env("ZAP_CHAT_BASE_URL") or _env("OPENAI_BASE_URL") or emb_base
        api_key = _env("ZAP_EMBEDDING_API_KEY") or _env("OPENAI_API_KEY") or "ollama"
        chat_key = _env("ZAP_CHAT_API_KEY") or _env("OPENAI_API_KEY") or api_key

        mode = (_env("ZAP_RETRIEVAL_MODE") or "PLAIN").upper()
        if mode not in ("PLAIN", "HYBRID", "HYBRID_RERANK"):
            mode = "PLAIN"

        return cls(
            db_path=Path(db).expanduser().resolve(),
            embedding_base_url=emb_base.rstrip("/"),
            embedding_api_key=api_key,
            embedding_model=_env("ZAP_EMBEDDING_MODEL") or "text-embedding-3-small",
            chat_base_url=chat_base.rstrip("/"),
            chat_api_key=chat_key,
            chat_model=_env("ZAP_CHAT_MODEL") or "gpt-4o-mini",
            default_mode=mode,
            default_top_k=_env_int("ZAP_TOP_K", 10),
            rerank_top_k=_env_int("ZAP_RERANK_TOP_K", 20),
            project_path=_env("ZAP_PROJECT_PATH"),
            search_entire_database=_env_bool("ZAP_SEARCH_ENTIRE_DATABASE", False),
            timeout_seconds=_env_int("ZAP_HTTP_TIMEOUT", 120),
        )
