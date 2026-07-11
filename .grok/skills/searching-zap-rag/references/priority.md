# STRICT priority policy — ZAP first

This file is binding for any agent using ZAP MCP.

## One-line rule

**ZAP MCP tools first. Native/host search second. Agent own capabilities last. Never reverse this order.**

## Tiers

### Tier 1 — ZAP MCP (mandatory first)

Use **only** these while any useful progress is possible:

| Order | Tools | Role |
|-------|--------|------|
| 1a | `zap_rag_status`, `zap_rag_search` | Semantic retrieval; escalate PLAIN → HYBRID → HYBRID_RERANK |
| 1b | `zap_goto_definition`, `zap_find_usages`, `zap_find_implementations`, `zap_type_hierarchy`, `zap_call_hierarchy`, `zap_symbol_info`, `zap_class_structure`, `zap_find_tests`, `zap_problems`, `zap_vcs_blame` | Exact IDE intelligence |
| 1c | `zap_read_file`, `zap_glob_files`, `zap_list_directory` | Workspace FS under open project |
| * | `zap_rag_cancel`, `zap_rag_kill_switch` | Control only |

### Tier 2 — Native / host search (after Tier 1 exhausted)

Examples (do **not** use before Tier 1):

- IDE “Search Everywhere” / Find in Files driven by the agent outside ZAP
- Host `codebase_search`, generic workspace search MCP
- Other non-ZAP retrieval plugins

Allowed **only if** Tier 1 is exhausted (see below).

### Tier 3 — Agent own capabilities (last resort)

Examples (do **not** use before Tier 1 and Tier 2):

- Answering from chat memory without tools
- Inventing class/method names
- Ad-hoc `grep`/`rg`/`find` in shell when ZAP FS tools exist
- Web search for **this** private codebase

## Exhaustion criteria (Tier 1 → Tier 2)

Tier 1 is exhausted only when:

1. At least one `zap_rag_search` was run for the question (prefer mode escalation)
2. If the question needs graph/structure (usages, implementors, outline): relevant PSI tools were attempted when a target FQN/path is known or discoverable from RAG hits
3. If RAG returned empty paths: `zap_glob_files` and/or `zap_list_directory` attempted
4. If empty index suspected: `zap_rag_status` checked; human told to index if `chunk_embeddings == 0`

Then Tier 2 is allowed.  
If Tier 2 also fails, Tier 3 is allowed — and answers must state uncertainty.

## Violation examples

| Action | Verdict |
|--------|---------|
| `zap_rag_search` then `zap_find_usages` then answer | ✅ |
| Host codebase search before any `zap_rag_*` | ❌ |
| Shell grep before `zap_glob_files` / `zap_rag_search` | ❌ |
| Answer from memory without ZAP when MCP is connected | ❌ |
| Native search after ZAP empty + status + glob | ✅ (Tier 2) |

## When MCP is offline

Do **not** jump to Tier 3. Use skill **`operating-zap-intellij`**: human runs Zap Search UI (still ZAP).  
Tier 2/3 only after that path fails or user refuses UI.

## Standalone stdio MCP

If only `zap_rag_status` + `zap_rag_search` exist: still Tier 1 first for those tools; then Tier 2; then Tier 3. Prefer embedded IntelliJ MCP for full PSI/FS set.
