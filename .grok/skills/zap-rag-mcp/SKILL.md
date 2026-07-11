---
name: zap-rag-mcp
description: >
  Use the ZAP RAG MCP server for read-only semantic code search (PLAIN, HYBRID,
  HYBRID_RERANK) over a ZAP IntelliJ SQLite index. Triggers: zap rag, zap mcp,
  rag search mcp, kilo zap, hybrid rerank search, codebase retrieval via MCP,
  /zap-rag-mcp. Does not write code or run agents—only fetch relevant snippets.
---

# ZAP RAG MCP skill

## What this is

The **ZAP RAG MCP** server exposes **only** retrieval from the same SQLite index
built by the **ZAP IntelliJ plugin**. Other tools (Kilo, Cursor, Claude Desktop,
Continue, Grok MCP) can call it to fetch relevant Java code chunks.

**Tools (only these):**

| Tool | Use when |
|------|----------|
| `zap_rag_status` | Check DB path, index counts, embedding model, modes |
| `zap_rag_search` | Run semantic search with a retrieval mode |

**Not exposed:** write tools, Deep agent, file edit, terminal.

## Modes

| `mode` | When to use | Requirements |
|--------|-------------|--------------|
| `PLAIN` | Default; fast vector search over code chunks | Index with embeddings; model name must match indexing |
| `HYBRID` | Intent + identity via class summaries + code | Index with **class summaries** generated |
| `HYBRID_RERANK` | Best ranking for ambiguous natural-language Qs | HYBRID data + chat API key for reranker |

Prefer:

1. `zap_rag_status` once if unsure the server/index is healthy.  
2. `PLAIN` for symbol-ish queries and speed.  
3. `HYBRID` when the question is about *purpose* / business behavior.  
4. `HYBRID_RERANK` when PLAIN/HYBRID top hits look mixed (costs one chat call).

## How to call

### Status

```
zap_rag_status()
```

### Search

```
zap_rag_search(
  query: "<natural language or code question>",
  mode: "PLAIN" | "HYBRID" | "HYBRID_RERANK",
  top_k: 5..15,
  entity_type: "ALL" | "class" | "method",
  project_path: optional absolute project root as stored in ZAP job_runs
)
```

**Response JSON fields (per hit):** `rank`, `score`, `mode`, `entity_type`, `name`,
`qualified_name`, `class_name`, `package`, `source_file`, `start_line`, `end_line`,
`snippet`, `graph_id`. Use `source_file` + lines as citations.

## Agent workflow (Kilo / coding agents)

1. Confirm MCP server `zap-rag` is configured and `zap_rag_status` → `ok: true`.  
2. For user code questions about **their indexed Java project**, call `zap_rag_search`
   **before** guessing APIs.  
3. Pass a clear `query` (user question or rewritten search terms).  
4. Choose mode as above; start with `PLAIN` unless summaries are known present.  
5. Cite `source_file:start_line` in the answer; do not invent paths not in results.  
6. If `count: 0` or warnings about missing summaries, tell the user to re-index in
   IntelliJ ZAP (with summaries for hybrid).  
7. Do **not** use this MCP to write/refactor files—retrieval only.

## Setup (for humans / host config)

Server lives in this repo: `server.py`.

Install once:

```powershell
cd zap-rag-mcp
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

Required env:

- `ZAP_DB_PATH` — absolute path to `rag.db` from ZAP settings  
- `ZAP_EMBEDDING_BASE_URL`, `ZAP_EMBEDDING_API_KEY`, `ZAP_EMBEDDING_MODEL`  
  (must match the model used at index time)  
- For `HYBRID_RERANK`: `ZAP_CHAT_BASE_URL`, `ZAP_CHAT_API_KEY`, `ZAP_CHAT_MODEL`  
- Optional: `ZAP_PROJECT_PATH`, `ZAP_RETRIEVAL_MODE`, `ZAP_TOP_K`

Example MCP host fragment:

```json
{
  "mcpServers": {
    "zap-rag": {
      "command": "<repo>/.venv/Scripts/python.exe",
      "args": ["<repo>/server.py"],
      "env": {
        "ZAP_DB_PATH": "C:/path/to/rag.db",
        "ZAP_EMBEDDING_BASE_URL": "http://127.0.0.1:11434/v1",
        "ZAP_EMBEDDING_API_KEY": "ollama",
        "ZAP_EMBEDDING_MODEL": "nomic-embed-text"
      }
    }
  }
}
```

Full docs: `README.md`.

## Slash command

`/zap-rag-mcp` — load this skill and prefer `zap_rag_search` for codebase retrieval.
