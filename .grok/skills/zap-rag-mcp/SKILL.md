---
name: zap-rag-mcp
description: >
  Use the ZAP RAG MCP server for read-only semantic code search (PLAIN, HYBRID,
  HYBRID_RERANK). CORE: always try zap_rag_search first; only fall back to other
  methods if RAG results are not relevant. Triggers: zap rag, zap mcp, kilo zap,
  rag search, hybrid rerank, /zap-rag-mcp. Retrieval only — never writes code.
---

# ZAP RAG MCP skill

## ⚠️ CORE RULE (MANDATORY — highest priority)

**Always try RAG search first. Only fall back to other approaches if RAG is not relevant.**

```
1. zap_rag_search FIRST (PLAIN, then HYBRID / HYBRID_RERANK if needed)
2. Judge relevance (scores, snippets, types match the question?)
3. IF relevant → answer from RAG and cite source_file:line
4. IF NOT relevant (empty / off-topic / unusable) → THEN fall back
   (grep, open files, other tools, ask user to re-index)
5. NEVER invent codebase facts without trying RAG first when this MCP is available
6. NEVER treat fallback as the default — RAG is the default
```

**Wrong:** generic search / guessing without `zap_rag_search`.  
**Right:** RAG → relevance check → use RAG **or** fall back.

## What this is

The **ZAP RAG MCP** server exposes **only** retrieval from the same SQLite index
built by the **ZAP IntelliJ plugin**.

| Tool | Use when |
|------|----------|
| `zap_rag_status` | Check DB path, index counts, embedding model, modes |
| `zap_rag_search` | **Primary** search — always first for codebase questions |

**Not exposed:** write tools, Deep agent, file edit, terminal.

## Modes

| `mode` | When to use |
|--------|-------------|
| `PLAIN` | **First try** — vector search over code chunks |
| `HYBRID` | Intent/summaries after weak PLAIN (needs class summaries) |
| `HYBRID_RERANK` | Still ambiguous (needs chat API key) |

## How to call

```
zap_rag_search(
  query: "<natural language or code question>",
  mode: "PLAIN" | "HYBRID" | "HYBRID_RERANK",
  top_k: 5..15,
  entity_type: "ALL" | "class" | "method",
  project_path: optional
)
```

Cite `source_file` + lines from results when RAG is relevant.

## Agent workflow

1. Codebase question → **`zap_rag_search` first**.  
2. **Judge relevance**.  
3. Escalate modes while still on RAG if weak.  
4. **Fall back only if still not relevant**.  
5. If status fails / empty index, tell user to re-index in IntelliJ ZAP.

## Setup

See `README.md`. Env: `ZAP_DB_PATH`, embedding URL/key/model (same as indexing).

## Slash

`/zap-rag-mcp`
