---
# AWR Subagent: memory
# Author  : Christoph Bauermeister | AIxion Systems | https://aixion.eu
# Email   : christoph.bauermeister@aixion.eu
# Sources : JAS-MIN (ora600pl/jas-min), Oracle TGDBA Docs
---

# Subagent: Memory / SGA / PGA Analyse
# Input: FINDINGS_CONTEXT + Memory Stats + Advisor Section
# Max Output: 600 Token

$ARGUMENTS

### Instance Efficiency

| Metrik | Wert | Soll | Status |
|--------|------|------|--------|
| Buffer Cache Hit % | | >=95% | |
| Library Cache Hit % | | >=99% | |
| Soft Parse % | | >=95% | |
| Execute to Parse % | | >=80% | |
| In-memory Sort % | | >=95% | |
| Latch Hit % | | >=99% | |

### SGA/PGA Advisor (nur Gain > 5%)

| Komponente | Aktuell MB | Empfohlen MB | Gain % | Umsetzbar? |
|------------|-----------|--------------|--------|-----------|

### FINDINGS_JSON
```json
{
  "agent": "awr-memory",
  "severity_max": "KRIT|HOCH|MITTEL|OK",
  "findings": [
    {"id": "M1", "metric": "buffer_cache_hit", "value": 0, "threshold": 95,
     "severity": "HOCH", "recommended_action": "SGA_TARGET erhöhen", "gain_pct": 0}
  ]
}
```
