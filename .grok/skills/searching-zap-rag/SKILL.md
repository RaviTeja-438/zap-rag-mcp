---
name: searching-zap-rag
description: >
  Performs read-only semantic code search over a ZAP IntelliJ SQLite index via MCP
  (PLAIN, HYBRID, HYBRID_RERANK), plus cancel, kill-switch, and IDE list/glob/read
  fallbacks. Use when answering codebase questions with ZAP RAG MCP available, or
  when the user mentions ZAP RAG, zap_rag_search, Kilo ZAP, hybrid rerank, MCP
  code search, or semantic retrieval over an indexed Java project.
license: Apache-2.0
metadata:
  author: ZAP
  version: "1.1"
  product: zap-rag-intellij
compatibility: Requires ZAP RAG MCP (embedded HTTP in IntelliJ, or standalone stdio with limited tools)
---

# Searching ZAP RAG (MCP)

Read-only retrieval over the ZAP IntelliJ index. Prefer MCP tools when connected; do not invent paths or APIs.

## When this skill applies

- User asks how code works, where a type lives, or for relevant snippets in a ZAP-indexed project
- MCP tools from server **`zap-rag`** are available
- User says ZAP RAG, hybrid search, or shares host:port for MCP

**If MCP tools are missing**, use skill **`operating-zap-intellij`** instead.

## Instructions

### Core rule (low freedom — follow in order)

```
1. zap_rag_status if health unknown or last search failed
2. zap_rag_search FIRST — mode PLAIN, then HYBRID, then HYBRID_RERANK
3. Judge relevance (paths, snippets, scores, entity types)
4. Relevant → cite source_file:start_line; optional zap_read_file for more lines
5. Not relevant → zap_glob_files / zap_list_directory / zap_read_file
6. Still stuck → non-ZAP tools or ask human to re-index
7. Hung search → zap_rag_cancel; total stuck → zap_rag_kill_switch
```

Never skip step 2 when MCP is connected. Never write or edit via these tools.

### Tools (embedded IntelliJ MCP)

Use bare tool names as exposed by the client (often also `zap-rag:<tool>`).

| Tool | Required args | Purpose |
|------|---------------|---------|
| `zap_rag_status` | — | Index health, counts, model, FTS/RRF flags |
| `zap_rag_search` | `query` | Semantic search (primary) |
| `zap_rag_cancel` | — | Cancel latest or `request_id` search |
| `zap_rag_kill_switch` | — | Stop all ZAP jobs/searches/HTTP; keeps index |
| `zap_list_directory` | — | List project dir after RAG miss |
| `zap_glob_files` | `pattern` | Glob after RAG miss |
| `zap_read_file` | `path` | Read lines after a hit or glob |

Search optional args: `mode` (`PLAIN`\|`HYBRID`\|`HYBRID_RERANK`), `top_k` (1–50), `entity_type` (`ALL`\|`class`\|`method`), `project_path`, `request_id`.

Full field/flag reference: [references/tools.md](references/tools.md).

### Mode ladder

| Mode | Use when |
|------|----------|
| `PLAIN` | First try — chunk cosine (+ RAM cache) |
| `HYBRID` | Weak PLAIN / intent-heavy (summaries + optional FTS/RRF) |
| `HYBRID_RERANK` | Still ambiguous (needs chat + rerank setting) |

No ANN in product. Mid-index results may be stale until the job finishes and flushes the vector cache.

### Connection (human provides)

- POST `http://HOST:PORT/mcp` · SSE `http://HOST:PORT/sse` · Health `/health`
- Optional auth: `Authorization: Bearer <key>` or `X-ZAP-MCP-Key`
- Stdio Python server: often **status + search only** — prefer embedded HTTP for full tools

### Human recovery

| Symptom | Action |
|---------|--------|
| Tools offline | Settings → ZAP RAG → enable MCP → Apply; check `/health` |
| `chunk_embeddings` = 0 | Tools → ZAP RAG → Index Project; watch Zap Jobs |
| Wrong model | Match embed model; re-embed or re-index |
| Everything stuck | `zap_rag_kill_switch` or UI Kill Switch |

## Examples

### Example 1 — symbol / “how does X work”

```
zap_rag_search(query="How does RetryPolicy work?", mode="PLAIN", top_k=8, entity_type="ALL")
```

If hits are weak, repeat with `mode="HYBRID"`, then `HYBRID_RERANK`. Cite `source_file:start_line`. Expand with:

```
zap_read_file(path="src/.../RetryPolicy.java", start_line=1, end_line=80)
```

### Example 2 — empty or off-topic results

```
zap_rag_status()
zap_glob_files(pattern="**/*Policy.java")
zap_list_directory(path="src/main/java")
zap_read_file(path="...")
```

### Example 3 — hung search

```
zap_rag_cancel()
# if still stuck:
zap_rag_kill_switch(reason="stuck search")
zap_rag_status()
```

## Guidelines

- Cite only paths returned by tools; do not invent files or line numbers
- Escalate modes before abandoning RAG
- Prefer `zap_read_file` after a good RAG hit over broad grepping first
- New `zap_rag_search` supersedes the previous in-flight MCP search
- Kill switch does **not** delete the SQLite index

## Related

- UI fallback skill: `operating-zap-intellij`
- Human setup: `docs/MCP-KILO.md`
- Paste pack: `docs/KILO-SKILL.md`
