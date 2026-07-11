# ZAP RAG IntelliJ — UI operations reference

## Contents

- Providers and Apply
- S-tier settings
- Indexing and re-embed
- Kill Switch locations
- Retrieval modes
- Build / install

## Providers and Apply

| Setting | Notes |
|---------|--------|
| Embedding provider | Required for index + every search |
| Chat provider | Required for class summaries and HYBRID_RERANK |
| Skeleton JAR | Optional; blank uses built-in default extractor |
| MCP server | Enable, host (`127.0.0.1` or `0.0.0.0`), port, optional API key |

**Apply** triggers: open-then-swap DB pool, MCP rebind, UI live-config rebind, vector cache flush when embedding identity changes.

Restart: loads `RagPersistentState` / `ZAP-RAG.xml`. Not a wipe.

## S-tier settings

| Setting | Effect |
|---------|--------|
| Cache vectors in RAM | Faster cosine after first load |
| Flush vector cache | Free RAM; next search reloads from DB |
| FTS + RRF fusion | Keyword FTS5 ranks fused with vectors |
| Query expansion | Glossary + reverse-Q (no LLM) |
| Multi-field summary embeds | Per-field vectors when indexing summaries |
| Re-embed all chunks… | New model vectors without full re-parse |
| Default retrieval mode | PLAIN / HYBRID / HYBRID_RERANK |
| Generate class summaries | Stronger HYBRID |
| Use LLM reranker | HYBRID_RERANK quality |

## Indexing and re-embed

1. **Tools → ZAP RAG → Index Project** (`Ctrl+Alt+R`)
2. Monitor **Zap Jobs** (status, progress, files)
3. After job complete: vector cache flushed for that DB
4. Re-embed: set model → Apply → **Re-embed all chunks…** → wait on Jobs

Mid-job search may see incomplete/stale RAM vectors until flush.

## Kill Switch locations

- Zap Jobs → emergency row **⏹ Kill Switch**
- Settings → ZAP RAG → Emergency
- Tools → ZAP RAG → Kill Switch (Stop All)
- MCP: `zap_rag_kill_switch` (when agent has MCP)

Keeps index on disk.

## Retrieval modes

| Mode | Use |
|------|-----|
| PLAIN | First try — chunk cosine |
| HYBRID | Intent/summary-heavy |
| HYBRID_RERANK | Ambiguous top-k |

No ANN — RAM cache + exact cosine.

## Build / install

```powershell
cd zap-rag-intellij
# set JAVA_HOME to OpenJDK 22
./gradlew.bat buildPlugin --no-daemon
# Install build/distributions/zap-rag-intellij-1.0.0.zip from Disk → restart
```
