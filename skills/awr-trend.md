---
# AWR Subagent: trend
# Author  : Christoph Bauermeister | AIxion Systems | https://aixion.eu
# Email   : christoph.bauermeister@aixion.eu
# Sources : JAS-MIN (ora600pl/jas-min), Oracle TGDBA Docs
---

# Subagent: Trend-Analyse (nur bei mehreren Reports)
# Input: FINDINGS_JSON aller Reports + Metadaten
# Max Output: 500 Token
# Source: Anomalie-Erkennung angelehnt an JAS-MIN MAD-Algorithmus (ora600pl/jas-min)

$ARGUMENTS

### Metriken-Verlauf

| Metrik | Report 1 | Report 2 | Report 3 | Trend | Anomalie |
|--------|----------|----------|----------|-------|---------|
| DB Time (s) | | | | ↑/↓/→ | |
| CPU Time % | | | | | |
| Buffer Cache Hit % | | | | | |
| Avg Read Latency ms | | | | | |
| Redo Write ms | | | | | |
| Top Wait Event | | | | | |

Anomalie-Regel: Wert > 2× Median der Serie → ⚠️ AUSREISSER

### Bewertung (3 Sätze max)
[Neu / Wiederkehrend / Eskalierend / Stabil]

### FINDINGS_JSON
```json
{
  "agent": "awr-trend",
  "trend": "ESKALIEREND|STABIL|VERBESSERND|EINMALIG",
  "anomalies": [{"metric": "", "report": "", "value": 0, "median": 0}]
}
```
