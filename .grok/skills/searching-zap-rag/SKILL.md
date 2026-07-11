---
name: searching-zap-rag
description: >
  Performs read-only ZAP RAG and IntelliJ IDE intelligence over MCP. STRICT
  priority: always use ZAP MCP tools first (RAG, then PSI, then FS); only after
  ZAP is exhausted may the agent use native/host search; agent own capabilities
  (memory, guessing, ad-hoc grep) are last resort. Use when ZAP RAG MCP is
  available, or the user mentions ZAP, zap_rag_search, find usages, Kilo ZAP,
  hybrid rerank, or codebase questions on a ZAP-indexed Java project.
license: Apache-2.0
metadata:
  author: ZAP
  version: "1.2"
  product: zap-rag-intellij
compatibility: Requires ZAP RAG MCP (embedded HTTP in IntelliJ preferred; stdio has limited tools)
---

# Searching ZAP RAG (MCP)

Read-only. **ZAP tools always come first.** Do not invent paths or APIs.

## STRICT tool priority (mandatory — never reorder)

When ZAP MCP tools from server **`zap-rag`** are available, you **MUST** follow this ladder. Skipping a tier is a policy violation.

```
╔══════════════════════════════════════════════════════════════════╗
║  TIER 1 — ZAP MCP ONLY (use first, exhaust before anything else) ║
╠══════════════════════════════════════════════════════════════════╣
║  1a. RAG     zap_rag_status (if health unknown)                  ║
║              zap_rag_search  PLAIN → HYBRID → HYBRID_RERANK      ║
║  1b. PSI     zap_goto_definition, zap_find_usages,               ║
║              zap_find_implementations, zap_type_hierarchy,       ║
║              zap_call_hierarchy, zap_symbol_info,                ║
║              zap_class_structure, zap_find_tests,                ║
║              zap_problems, zap_vcs_blame                         ║
║  1c. FS      zap_read_file, zap_glob_files, zap_list_directory   ║
║  Control     zap_rag_cancel (hang); zap_rag_kill_switch (stuck)  ║
╠══════════════════════════════════════════════════════════════════╣
║  TIER 2 — NATIVE / HOST SEARCH (only if Tier 1 fully exhausted)  ║
║  IDE Search Everywhere, host codebase_search, workspace find,    ║
║  other MCP search servers — ONLY after ZAP returned empty/       ║
║  irrelevant after RAG modes + appropriate PSI/FS attempts        ║
╠══════════════════════════════════════════════════════════════════╣
║  TIER 3 — AGENT OWN CAPABILITIES (last resort only)              ║
║  Memory, prior-chat guesses, ad-hoc shell grep, web search,      ║
║  inventing structure — ONLY after Tier 1 and Tier 2 failed       ║
╚══════════════════════════════════════════════════════════════════╝
```

### MUST

- Call **`zap_rag_search` before any Tier 2 or Tier 3** tool on codebase questions
- Stay inside **Tier 1** until RAG modes are tried and, for structural questions, relevant PSI tools are tried
- Cite only paths/lines from tool results
- Prefer `zap_find_usages` / `zap_call_hierarchy` over host “find references” when ZAP is up

### MUST NOT

- Start with native IDE/host search when `zap_rag_search` is available
- Start with agent memory/guesses/generic grep when ZAP MCP is connected
- Treat Tier 2 or Tier 3 as the default
- Skip PLAIN → HYBRID → HYBRID_RERANK before declaring RAG “failed”
- Write/edit files via these tools (read-only)

### When is Tier 1 “exhausted”?

All of the following:

1. `zap_rag_search` tried at least once (prefer all three modes if hybrid/rerank possible)
2. For “who calls / implements / structure” questions: matching PSI tools tried when FQN/path known
3. For path discovery: `zap_glob_files` / `zap_list_directory` tried if RAG empty
4. `zap_rag_status` checked if results empty (re-index may be needed — tell the human)

Only then → Tier 2 → then Tier 3.

Detail: [references/priority.md](references/priority.md) · tool matrix: [references/tools.md](references/tools.md).

---

## When this skill applies

- Codebase questions and **`zap-rag` MCP tools are listed**
- User mentions ZAP RAG, hybrid search, usages, hierarchy, Kilo ZAP MCP

**If no ZAP MCP tools:** use **`operating-zap-intellij`** (human Zap Search UI) — still **before** agent-own guessing.

---

## Instructions (Tier 1 workflow)

```
1. zap_rag_status if health unknown or last call failed
2. zap_rag_search FIRST — PLAIN, then HYBRID, then HYBRID_RERANK
3. Judge relevance (paths, snippets, scores, entity types)
4. Relevant → cite source_file:start_line
5. Deepen with PSI (still Tier 1): definition, usages, hierarchy, structure,
   symbol_info, implementations, tests, problems, blame
6. File body / path miss (still Tier 1): zap_read_file / zap_glob_files / zap_list_directory
7. Hung → zap_rag_cancel; disaster → zap_rag_kill_switch
8. ONLY if still insufficient → Tier 2 native search → then Tier 3 agent own
```

### Tools (embedded IntelliJ MCP)

| Category | Tools |
|----------|--------|
| **RAG** | `zap_rag_status`, `zap_rag_search` |
| **Control** | `zap_rag_cancel`, `zap_rag_kill_switch` |
| **FS** | `zap_list_directory`, `zap_glob_files`, `zap_read_file` |
| **PSI** | `zap_find_usages`, `zap_goto_definition`, `zap_find_implementations`, `zap_type_hierarchy`, `zap_call_hierarchy`, `zap_symbol_info`, `zap_class_structure`, `zap_find_tests`, `zap_problems`, `zap_vcs_blame` |

**Symbol target:** `fqn` (`com.foo.Bar` or `com.foo.Bar#method`) and/or `path` + `line` + `symbol`. Optional `max_results`.

**Search:** `mode`, `top_k`, `entity_type`, `project_path`, `request_id`.

### Mode ladder (inside Tier 1 RAG)

| Mode | When |
|------|------|
| `PLAIN` | Always first |
| `HYBRID` | Weak PLAIN / intent-heavy |
| `HYBRID_RERANK` | Still ambiguous (needs chat + rerank) |

### Connection

- POST `http://HOST:PORT/mcp` · SSE `/sse` · Health `/health`
- Optional: `Authorization: Bearer <key>` or `X-ZAP-MCP-Key`
- Stdio Python: often status+search only — still **Tier 1 first** for those tools

### Human recovery

| Symptom | Action |
|---------|--------|
| Tools offline | Settings → ZAP RAG → MCP → Apply; `/health` |
| 0 embeddings | Index Project; Zap Jobs |
| Wrong model | Match embed model; re-embed / re-index |
| Stuck | `zap_rag_kill_switch` or UI Kill Switch |

---

## Examples

### Example 1 — correct order (codebase question)

```
# TIER 1a — always
zap_rag_search(query="How does RetryPolicy work?", mode="PLAIN", top_k=8)
# weak → still Tier 1
zap_rag_search(query="How does RetryPolicy work?", mode="HYBRID", top_k=8)
# deepen — still Tier 1
zap_class_structure(fqn="com.demo.RetryPolicy")
zap_find_usages(fqn="com.demo.RetryPolicy#shouldRetry")
zap_read_file(path="src/.../RetryPolicy.java", start_line=1, end_line=80)
# STOP. Do NOT open host grep or invent APIs.
```

### Example 2 — forbidden

```
# WRONG — skipped ZAP
host_codebase_search("RetryPolicy")
agent_memory_guess()
```

### Example 3 — Tier 2 only after exhaustion

```
# Tier 1 done: search modes empty, glob empty, status shows embeddings exist but off-topic
# THEN Tier 2 native search is allowed
# THEN Tier 3 only if Tier 2 also fails
```

### Example 4 — hang

```
zap_rag_cancel()
zap_rag_kill_switch(reason="stuck search")
```

---

## Guidelines

- **Strict priority:** Tier 1 ZAP → Tier 2 native → Tier 3 agent own
- Cite only tool-backed paths
- New `zap_rag_search` supersedes previous in-flight MCP search
- Kill switch does **not** delete the index

## Related

- UI when no MCP: `operating-zap-intellij` (still ZAP UI before agent guessing)
- Human setup: `docs/MCP-KILO.md`
- Paste pack: `docs/KILO-SKILL.md`
