# ZAP RAG MCP — full tool reference

**STRICT priority:** see [priority.md](priority.md) — Tier 1 ZAP (this entire matrix) before native search or agent own capabilities.

## Contents

- Server
- RAG tools
- Control tools
- FS tools
- PSI / IDE intelligence tools
- Symbol targeting
- Relevance checklist

## Server

- MCP server name: `zap-rag`
- POST `/mcp` · SSE `/sse` · Health `/health`
- Fully qualified form when needed: `zap-rag:zap_find_usages`

## RAG tools

### `zap_rag_status`

No args. Returns counts, model, FTS/RRF/expand/cache flags, `tools` list, active searches.

### `zap_rag_search`

| Arg | Required | Notes |
|-----|----------|--------|
| `query` | yes | NL or code question |
| `mode` | no | `PLAIN` \| `HYBRID` \| `HYBRID_RERANK` |
| `top_k` | no | 1–50 |
| `entity_type` | no | `ALL` \| `class` \| `method` |
| `project_path` | no | Scope multi-project DB |
| `request_id` | no | Cancel tracking |

## Control tools

### `zap_rag_cancel`

`request_id` optional (omit = latest).

### `zap_rag_kill_switch`

`reason` optional. Stops all ZAP jobs/searches/HTTP; keeps index.

## FS tools (read-only)

| Tool | Args | Limits |
|------|------|--------|
| `zap_list_directory` | `path?` | max 200 entries |
| `zap_glob_files` | `pattern*`, `under?` | max 100 files |
| `zap_read_file` | `path*`, `start_line?`, `end_line?` | ~80k chars; under project root |

## PSI / IDE intelligence (read-only, needs open project + indexing)

Symbol tools accept **`fqn` and/or `path`+`line`+`symbol`**.

| Tool | Extra args | Returns |
|------|------------|---------|
| `zap_find_usages` | `max_results` | usage locations + snippets |
| `zap_goto_definition` | — | definition location, signature, javadoc |
| `zap_find_implementations` | `max_results` | implementing classes or overriding methods |
| `zap_type_hierarchy` | `max_results`, `depth` | supers + subtypes |
| `zap_call_hierarchy` | `direction` (`callers`\|`callees`\|`both`), `max_results` | callers and/or callees |
| `zap_symbol_info` | — | kind, modifiers, signature, javadoc |
| `zap_class_structure` | — | fields, methods, constructors, inners |
| `zap_find_tests` | `max_results` | related tests + classes under test |
| `zap_problems` | `path?`, `severity`, `max_results` | ERROR/WARNING/INFO highlights |
| `zap_vcs_blame` | `path*`, `start_line`, `end_line`, `max_lines` | revision/author per line |

### Symbol targeting

| Form | Example |
|------|---------|
| Class FQN | `com.demo.RetryPolicy` |
| Method FQN | `com.demo.RetryPolicy#shouldRetry` |
| Path + line | `path=src/.../X.java`, `line=42` |
| Path + symbol | `path=...`, `symbol=shouldRetry` |

Dumb mode (IDE still indexing) → tools return a clear error; retry after indexing.

`zap_problems` without path scans **open editors** only.

`zap_vcs_blame` requires VCS mapping + annotation provider (e.g. Git enabled).

## Relevance checklist

1. RAG hit answers “about this”
2. Usages/hierarchy answer “who calls / who implements”
3. Structure/symbol_info for API surface
4. Problems for broken code context
5. Blame for history
6. FS only when path discovery fails
