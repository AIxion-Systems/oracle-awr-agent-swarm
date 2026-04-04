---
# AWR Oracle Agent Swarm — Orchestrator
# Author  : Christoph Bauermeister | AIxion Systems | https://aixion.eu
# Email   : christoph.bauermeister@aixion.eu
# Sources : JAS-MIN (ora600pl/jas-min), Oracle TGDBA Docs, Anthropic Claude Code
---

# AWR Orchestrator — Triage & Dispatch

Report(s): $ARGUMENTS

## SCHRITT 1 — TRIAGE (max 300 Token Output)

Scanne den AWR-Report schnell. Identifiziere NUR welche Bereiche aktiv sind.
Kein Fliesstext. Nur diese Tabelle:

| Bereich | Aktiv? | Schwere | Subagent |
|---------|--------|---------|----------|
| ORA-Errors / Alert Log | JA/NEIN | KRIT/HOCH/MITTEL/OK | awr-errors |
| Wait Events > Schwellenwert | JA/NEIN | | awr-waits |
| Storage / I/O Latenz | JA/NEIN | | awr-io |
| SQL Ressourcen-Verbrauch | JA/NEIN | | awr-sql |
| Memory / SGA / PGA | JA/NEIN | | awr-memory |

Mehrere Reports übergeben? → Trend-Subagent awr-trend ebenfalls starten.

---

## SCHRITT 2 — SUBAGENT DISPATCH (parallel)

Starte PARALLEL alle Subagents mit Schwere KRIT oder HOCH.
Bereiche mit Status OK überspringen → Token sparen.

Übergib jedem Subagent einen kompakten Kontext-Block (kein rohes HTML):

```
FINDINGS_CONTEXT:
db_version:     [aus Report]
snap_begin:     [Snapshot-ID]
snap_end:       [Snapshot-ID]
timeframe:      [HH:MM - HH:MM]
db_time_total_s:[Wert]
top3_waits:     [Event1|pct, Event2|pct, Event3|pct]
relevant_section: [NUR den für diesen Subagent relevanten AWR-Abschnitt]
```

Regel: Jeder Subagent erhält ONLY seinen eigenen Abschnitt — nicht den ganzen Report.

---

## SCHRITT 3 — MERGE & AUSGABE

Sammle FINDINGS_JSON aus allen Subagents.
Übergib alle Findings an awr-fix für die Arbeitsanleitung.
Gib dann aus:

### TEIL 1 — FEHLER-ZUSAMMENFASSUNG
[Kompakt-Output aus awr-errors + awr-waits]

### TEIL 2 — ANALYSEWERKZEUGE
[SQL-Queries und OS-Kommandos aus awr-io + awr-sql + awr-memory]

### TEIL 3 — ARBEITSANLEITUNG
[Output aus awr-fix, sortiert: KRIT → HOCH → MITTEL]

### TEIL 4 — TREND (nur bei mehreren Reports)
[Output aus awr-trend]

---

## INTERNE REGELN (nicht ausgeben)
- Triage: max 300 Token
- Pro Subagent: max 600 Token
- Merge-Output: max 2000 Token gesamt
- Kein Fliesstext — nur Tabellen und Code-Blöcke
- Bei RAC: INST_ID-Filter in allen V$-Queries ergänzen
- Bei CDB/PDB: CDB$ROOT vs. PDB-Kontext angeben
- Wartungsfenster-Pflicht: DROP, TRUNCATE, REBUILD non-ONLINE, Shutdown-Parameter
- Jede Änderung braucht Rollback-Schritt
- Sprache des Users übernehmen (DE/EN)
