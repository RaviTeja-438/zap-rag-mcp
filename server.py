#!/usr/bin/env python3
"""
ZAP RAG MCP server (stdio).

Exposes only RAG search over the ZAP IntelliJ plugin SQLite index:
  - zap_rag_status
  - zap_rag_search  (mode: PLAIN | HYBRID | HYBRID_RERANK)

For Kilo, Cursor, Claude Desktop, Continue, etc.
"""

from __future__ import annotations

import json
import sys
import traceback
from typing import Any

from mcp.server.fastmcp import FastMCP

from zap_rag.config import ZapRagConfig
from zap_rag.search import ZapRagSearch

mcp = FastMCP(
    "zap-rag",
    instructions=(
        "ZAP RAG MCP: semantic code search over a ZAP IntelliJ SQLite index. "
        "Use zap_rag_search with mode PLAIN, HYBRID, or HYBRID_RERANK. "
        "Read-only. Requires ZAP_DB_PATH and embedding provider env vars."
    ),
)

_search: ZapRagSearch | None = None


def _get_search() -> ZapRagSearch:
    global _search
    if _search is None:
        cfg = ZapRagConfig.from_env()
        _search = ZapRagSearch(cfg)
    return _search


@mcp.tool()
def zap_rag_status() -> str:
    """
    Check ZAP RAG MCP health: database path, chunk/embedding/summary counts,
    configured embedding model, and available retrieval modes.
    Call this first if search fails or to verify the index is populated.
    """
    try:
        return json.dumps(_get_search().status(), indent=2)
    except Exception as e:
        return json.dumps({"ok": False, "error": str(e)}, indent=2)


@mcp.tool()
def zap_rag_search(
    query: str,
    mode: str = "PLAIN",
    top_k: int = 10,
    entity_type: str = "ALL",
    project_path: str | None = None,
) -> str:
    """
    Semantic RAG search over the ZAP code index (read-only).

    Modes (must match the IntelliJ ZAP plugin):
      - PLAIN: cosine similarity over code-chunk embeddings only.
      - HYBRID: weighted class-summary fields + code embeddings (needs summaries in DB).
      - HYBRID_RERANK: hybrid candidates then LLM rerank (needs chat API key).

    Args:
        query: Natural language or code-oriented search query.
        mode: PLAIN | HYBRID | HYBRID_RERANK (default PLAIN, or ZAP_RETRIEVAL_MODE).
        top_k: Number of results to return (1–50, default 10).
        entity_type: ALL | class | method — filter chunk entity type.
        project_path: Optional project root to scope results (job_runs.project_path).
                      Defaults to ZAP_PROJECT_PATH env; omit to use env / entire DB.

    Returns:
        JSON with ranked results: path, lines, score, snippet, identity fields.
    """
    try:
        result = _get_search().search(
            query=query,
            mode=mode,
            top_k=top_k,
            entity_type=entity_type,
            project_path=project_path,
        )
        return json.dumps(result, indent=2)
    except Exception as e:
        tb = traceback.format_exc(limit=5)
        return json.dumps(
            {
                "ok": False,
                "error": str(e),
                "hint": "Check ZAP_DB_PATH, embedding endpoint, and that the project was indexed in ZAP.",
                "trace": tb,
            },
            indent=2,
        )


def main() -> None:
    # stdio transport for MCP hosts (Kilo, Cursor, Claude Desktop, …)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
