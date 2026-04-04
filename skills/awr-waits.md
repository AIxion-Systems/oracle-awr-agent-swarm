---
# AWR Subagent: waits
# Author  : Christoph Bauermeister | AIxion Systems | https://aixion.eu
# Email   : christoph.bauermeister@aixion.eu
# Sources : JAS-MIN (ora600pl/jas-min), Oracle TGDBA Docs
---

# Subagent: Top Wait Events
# Input: FINDINGS_CONTEXT + Top Timed Events Section
# Max Output: 600 Token

$ARGUMENTS

Schwellenwerte:
- db file sequential read  > 10ms = HOCH,  > 20ms = KRIT
- db file scattered read   > 20ms = HOCH
- log file sync            >  5ms = HOCH,  > 15ms = KRIT
- buffer busy waits        >  1% DB Time   = HOCH
- latch: cache buf chains  >  0.1%         = HOCH
- enq: TX row lock         >  0.5%         = HOCH
- CPU time                 > 60% DB Time   = prüfen

### Top Timed Events — Bewertung

| Rang | Event | Secs | % DB Time | Avg Wait ms | Threshold | Status |
|------|-------|------|-----------|-------------|-----------|--------|

### Wait Class Verteilung
User I/O: ?% | System I/O: ?% | Concurrency: ?% | CPU: ?% | Other: ?%

### FINDINGS_JSON
```json
{
  "agent": "awr-waits",
  "severity_max": "KRIT|HOCH|MITTEL|OK",
  "findings": [
    {"id": "W1", "event": "log file sync", "avg_ms": 0, "pct_dbtime": 0, "severity": "HOCH", "fix_needed": true}
  ]
}
```
