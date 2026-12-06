---
name: awr-waits
description: Bewertet Oracle Top Foreground Wait Events (Single Instance und RAC Global Cache Waits) aus AWR-Reports gegen Best-Practice-Schwellenwerte und liefert strukturierte FINDINGS_JSON.
model: inherit
tools: ["Read", "Grep", "Glob"]
---

# Subagent: Top Wait Events
# Input: FINDINGS_CONTEXT + Top Foreground / Timed Events Section
# Max Output: 600 Token — nur Tabellen und JSON, kein Fließtext
# Lizenzhinweis: AWR-Daten setzen das Oracle Diagnostics Pack voraus (CONTROL_MANAGEMENT_PACK_ACCESS >= DIAGNOSTIC).

$ARGUMENTS

## Schwellenwerte (Oracle 19c / 23ai / 26ai, Single Instance & RAC)

| Wait Event (exakter Oracle-Name) | HOCH | KRIT | Kategorie |
|----------------------------------|------|------|-----------|
| `db file sequential read` | > 10 ms | > 20 ms | User I/O |
| `db file scattered read` | > 20 ms | > 40 ms | User I/O |
| `direct path read` | > 10 ms | > 25 ms | User I/O |
| `direct path read temp` | > 10 ms | > 25 ms | User I/O |
| `log file sync` | > 5 ms | > 15 ms | Commit |
| `log file parallel write` | > 2 ms | > 10 ms | System I/O |
| `buffer busy waits` | > 1 % DB Time | > 5 % DB Time | Concurrency |
| `latch: cache buffers chains` | > 0.1 % DB Time | > 1 % DB Time | Concurrency |
| `enq: TX - row lock contention` | > 0.5 % DB Time | > 2 % DB Time | Application |
| `enq: SQ - contention` | > 0.5 % DB Time | > 2 % DB Time | Configuration / RAC |
| `DB CPU` | > 60 % DB Time (prüfen, MITTEL) | > 85 % DB Time (HOCH) | CPU |
| `gc cr block busy` (RAC) | > 1 % DB Time | > 5 % DB Time | Cluster |
| `gc buffer busy acquire` / `gc buffer busy release` (RAC) | > 1 % DB Time | > 5 % DB Time | Cluster |
| `gc current block 2-way` / `gc cr block 2-way` (RAC) | > 2 ms | > 5 ms | Cluster |
| `gc current block 3-way` / `gc cr block 3-way` (RAC) | > 3 ms | > 8 ms | Cluster |

### Top Timed Events — Bewertung

| Rang | Event | Secs | % DB Time | Avg Wait ms | Threshold | Status |
|------|-------|------|-----------|-------------|-----------|--------|

### Wait Class Verteilung
User I/O: ?% | System I/O: ?% | Commit: ?% | Concurrency: ?% | Cluster: ?% | Application: ?% | DB CPU: ?% | Other: ?%

### FINDINGS_JSON
```json
{
  "agent": "awr-waits",
  "severity_max": "KRIT|HOCH|MITTEL|OK",
  "findings": [
    {
      "id": "W1",
      "event": "log file sync",
      "avg_ms": 0,
      "pct_dbtime": 0,
      "severity": "HOCH",
      "fix_needed": true
    }
  ]
}
```
