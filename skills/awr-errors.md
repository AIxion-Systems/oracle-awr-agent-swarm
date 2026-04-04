---
# AWR Subagent: errors
# Author  : Christoph Bauermeister | AIxion Systems | https://aixion.eu
# Email   : christoph.bauermeister@aixion.eu
# Sources : JAS-MIN (ora600pl/jas-min), Oracle TGDBA Docs
---

# Subagent: ORA-Errors & Alert Log
# Input: FINDINGS_CONTEXT + Alert-Log-Abschnitt des AWR
# Max Output: 600 Token — nur Tabellen, kein Fliesstext

$ARGUMENTS

## ANALYSE

### ORA-Errors

| ORA-Code | Text (kurz) | Anzahl | Zeitraum | Schwere |
|----------|-------------|--------|----------|---------|

Keine Fehler → Zeile: "Keine ORA-Errors im Snapshot-Zeitraum"

### FINDINGS_JSON
```json
{
  "agent": "awr-errors",
  "severity_max": "KRIT|HOCH|MITTEL|OK",
  "findings": [
    {"id": "E1", "code": "ORA-XXXXX", "count": 0, "severity": "KRIT", "fix_needed": true}
  ]
}
```
