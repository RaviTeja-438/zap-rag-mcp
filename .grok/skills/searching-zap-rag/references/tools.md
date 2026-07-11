# ZAP RAG MCP — tool reference

Load this when implementing calls or debugging tool responses.

## Server

- MCP server name: `zap-rag` (embedded IntelliJ JSON-RPC)
- Protocol: MCP tools/list + tools/call over HTTP POST `/mcp` (or SSE `/sse`)
- Fully qualified form (when client requires it): `zap-rag:zap_rag_search`, etc.

## `zap_rag_status`

No arguments.

| Field | Meaning |
|-------|---------|
| `ok` | DB pool open |
| `db_path` | SQLite path |
| `code_chunks` / `chunk_embeddings` / `class_summaries_with_embedding` | Index fill |
| `glossary_terms` | Query-expand glossary size |
| `embedding_model` | Must match stored vectors |
| `default_retrieval_mode` | Settings default |
| `fts_rrf_enabled` | FTS5 + RRF fusion |
| `query_expand_enabled` | Glossary / reverse-Q expand |
| `multi_field_embed` | Per-field summary vectors |
| `vector_cache_enabled` | RAM embedding cache |
| `active_searches` | In-flight MCP searches |
| `kill_switch_generation` | Monotonic kill generation |
| `tools` | Comma-separated tool list |

## `zap_rag_search`

| Arg | Type | Required | Notes |
|-----|------|----------|--------|
| `query` | string | yes | Natural language or code-oriented |
| `mode` | enum | no | `PLAIN` \| `HYBRID` \| `HYBRID_RERANK` |
| `top_k` | int | no | 1–50, default 10 |
| `entity_type` | enum | no | `ALL` \| `class` \| `method` |
| `project_path` | string | no | Scope to `job_runs.project_path` |
| `request_id` | string | no | For cancel / client tracking |

### Result shape

- Top: `request_id`, `query`, `mode`, `count`, `embedding_model`
- `results[]`: `rank`, `score`, `entity_type`, `name`, `qualified_name`, `class_name`, `package`, `source_file`, `start_line`, `end_line`, `snippet`, `graph_id`
- Cancelled: `{ "cancelled": true, "request_id", "message" }`

### Modes

| Mode | Pipeline | Needs |
|------|----------|--------|
| `PLAIN` | Cosine over chunk embeddings | Chunks + embeddings |
| `HYBRID` | Summaries + code + optional FTS/RRF/expand/multi-field | Summaries preferred |
| `HYBRID_RERANK` | Hybrid + LLM rerank | Chat provider + rerank setting |

## `zap_rag_cancel`

| Arg | Notes |
|-----|--------|
| `request_id` | Optional; omit = cancel latest |

## `zap_rag_kill_switch`

| Arg | Notes |
|-----|--------|
| `reason` | Optional log string |

Stops index jobs, UI/MCP searches, embed/LLM HTTP, re-embed. Does not delete index.

## IDE fallbacks

### `zap_list_directory`

| Arg | Notes |
|-----|--------|
| `path` | Relative to project root; default `.` |

### `zap_glob_files`

| Arg | Notes |
|-----|--------|
| `pattern` | Required, e.g. `**/*Service.java` |
| `under` | Optional subdirectory |

### `zap_read_file`

| Arg | Notes |
|-----|--------|
| `path` | Required |
| `start_line` / `end_line` | Optional 1-based |

## Relevance checklist

**Relevant:** snippet answers the question; path matches domain; entity names match intent.

**Not relevant:** `count == 0`; unrelated packages; boilerplate-only snippets → escalate mode or IDE fallbacks.
