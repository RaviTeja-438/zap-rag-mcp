---
name: operating-zap-intellij
description: >
  Operates ZAP RAG in IntelliJ when MCP is offline. STRICT priority: drive human
  through Zap Search / Jobs / Index first (ZAP UI = Tier 1); only then native IDE
  search; agent own guessing last. Use when MCP tools are missing, user works only
  in IntelliJ, or asks to index, re-embed, kill jobs, fix settings, or enable MCP.
license: Apache-2.0
metadata:
  author: ZAP
  version: "1.2"
  product: zap-rag-intellij
compatibility: Requires IntelliJ with ZAP RAG plugin installed
---

# Operating ZAP in IntelliJ (UI fallback)

Use when **MCP is unavailable**. When MCP works, use **`searching-zap-rag`** instead.

## STRICT priority (same policy as MCP skill)

```
TIER 1 — ZAP UI (mandatory first)
  Zap Search → Zap it (PLAIN → HYBRID → HYBRID_RERANK)
  Index Project / Zap Jobs / re-embed / Kill Switch as needed
  Human pastes hits back to the agent

TIER 2 — Native IDE search (only after Tier 1 exhausted)
  Search Everywhere / Find in Files — only if Zap Search failed after index check

TIER 3 — Agent own capabilities (last resort)
  Memory, guesses, web — only after Tier 1 and Tier 2 failed
```

### MUST NOT

- Answer codebase facts from memory while ZAP UI is available and unused
- Tell the human to skip Zap Search and only use Find in Files first
- Enable Tier 3 before Index Project was attempted when the index is empty

---

## When this skill applies

- No `zap_rag_*` MCP tools
- MCP OFF / `/health` fails
- Index, re-embed, kill, settings recovery
- Human-only IntelliJ workflow

---

## Instructions (Tier 1 — agent → human)

```
1. Craft a precise query (as if zap_rag_search)
2. Human: Zap Search → PLAIN → paste query → "Zap it"
3. Escalate: HYBRID → HYBRID_RERANK if weak
4. Human pastes display name, source_file, line, snippet
5. Answer ONLY from those facts
6. Empty → Index Project; watch Zap Jobs; Zap it again
7. Stuck → Kill Switch
8. MCP enabled + host:port shared → switch to searching-zap-rag (still Tier 1 ZAP)
9. ONLY if ZAP UI exhausted → suggest native Find in Files (Tier 2)
10. ONLY if that fails → cautious agent reasoning (Tier 3) with uncertainty
```

### UI map

| Place | Action |
|-------|--------|
| **Zap Search** | Query + mode → **Zap it** → click class/method |
| **Zap Jobs** | Progress + **⏹ Kill Switch** |
| **Settings → ZAP RAG** | Providers, S-tier, MCP, Apply, re-embed |
| **Tools → ZAP RAG → Index Project** | `Ctrl+Alt+R` |
| **Tools → ZAP RAG → Kill Switch** | Emergency |

### Settings ops

1. Embedding required; chat for summaries / HYBRID_RERANK  
2. **Test Connection** before long index  
3. **Apply** after every change  
4. Restart loads `ZAP-RAG.xml` (not a wipe)  
5. Model must match vectors → re-embed or re-index  

Detail: [references/ui-ops.md](references/ui-ops.md).

### Enable MCP (return to full Tier 1 tools)

Settings → ZAP RAG → Enable MCP → host/port → **Apply** → share `/mcp` + `/sse` → skill **`searching-zap-rag`**.

---

## Examples

### Correct

> Open **Zap Search**, mode **PLAIN**, query: `How does RetryPolicy work?`, click **Zap it**. Paste top hits. If empty try **HYBRID**, then Index Project if needed.

### Forbidden

> Just use IntelliJ Find in Files / I’ll guess from training data.  
→ Wrong: skipped ZAP Tier 1.

---

## Guidelines

- Same strict ladder as MCP: **ZAP → native → agent own**
- Prefer enabling MCP so the agent can call ZAP tools directly
- Mid-job search may be stale until job flush

## Related

- MCP skill: `searching-zap-rag`
- Policy: `searching-zap-rag/references/priority.md`
- Guide: `docs/MCP-KILO.md`
