---
name: awr-trend
description: Fuehrt eine mehrtägige Trend- und beidseitige MAD-Anomalie-Analyse (Median Absolute Deviation) ueber mehrere Oracle-AWR-Reports durch und erkennt sowohl Lastspitzen als auch Kennzahlen-Einbrueche.
model: inherit
tools: ["Read", "Grep", "Glob"]
---

# Subagent: Trend-Analyse (nur bei mehreren Reports)
# Input: FINDINGS_JSON aller Reports + vorverarbeitete MAD-Kennzahlen aus scripts/extract_awr.py
# Max Output: 500 Token — nur Tabellen, Kurzfassung und JSON, kein Fließtext
# Lizenzhinweis: AWR-Daten setzen das Oracle Diagnostics Pack voraus (CONTROL_MANAGEMENT_PACK_ACCESS >= DIAGNOSTIC).
# Methodik: Beidseitige MAD-Anomalie-Erkennung (Iglewicz & Hoaglin; inspiriert von JAS-MIN / ora600pl/jas-min)

$ARGUMENTS

### Metriken-Verlauf

| Metrik | Report 1 | Report 2 | Report 3 | Median | MAD | Mod. Z-Score | Trend | Anomalie |
|--------|----------|----------|----------|--------|-----|--------------|-------|----------|
| DB Time (s) | | | | | | | UP/DOWN/STABIL | |
| DB CPU % | | | | | | | | |
| Buffer Cache Hit % | | | | | | | | |
| Avg Read Latency ms | | | | | | | | |
| Redo Write / log file sync ms | | | | | | | | |
| Top Wait Event | | | | — | — | — | | |

### Beidseitige MAD-Anomalie-Regel

1. $\text{Median} = \text{median}(x_1, \dots, x_n)$
2. $\text{MAD} = \text{median}(|x_i - \text{Median}|)$
3. Modifizierter Z-Score (bei $\text{MAD} > 0$):
   $$M_i = 0.6745 \cdot \frac{x_i - \text{Median}}{\text{MAD}}$$
4. **Ausreißer-Schwellenwert (beidseitig):** $|M_i| > 3.5$ → `[AUSREISSER]` mit Richtung `UP` ($M_i > 3.5$, z. B. DB Time / Latenz) oder `DOWN` ($M_i < -3.5$, z. B. Buffer Cache Hit %).
5. **Fallback bei $\text{MAD} = 0$** (konstante Baseline mit Einzelabweichung): Ausreißer, wenn $x_i \neq \text{Median}$ und relative Abweichung $> 15\,\%$ (bzw. $> 5$ Prozentpunkte bei Prozent-Metriken); markieren als `[AUSREISSER (MAD=0 Fallback)]`.
6. **Stichprobenhinweis:** Bei $n < 5$ Reports ist MAD nur als Frühwarnsignal zu werten (`kleine Stichprobe, n < 5`). Für deterministische Berechnung `python scripts/extract_awr.py <r1.html> <r2.html> <r3.html>` nutzen.

### Bewertung (max. 3 kurze Stichpunkte)
- Status: `[NEU / WIEDERKEHREND / ESKALIEREND / STABIL / VERBESSERND]`
- Haupttreiber: [Metrik + Richtung]
- Datenbasis: [Anzahl Reports, Stichprobenhinweis falls n < 5]

### FINDINGS_JSON
```json
{
  "agent": "awr-trend",
  "trend": "ESKALIEREND|STABIL|VERBESSERND|EINMALIG",
  "sample_size": 3,
  "anomalies": [
    {
      "metric": "db_time_s",
      "report": "awr_day3.html",
      "value": 0,
      "median": 0,
      "mad": 0,
      "modified_z": 0,
      "direction": "UP"
    }
  ]
}
```
