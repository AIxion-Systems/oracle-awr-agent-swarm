# Live-Demo: Oracle AWR Agent Swarm

Diese Demo führt vollständig offline und ohne Datenbankverbindung durch die Validierung der Skills/Subagenten, die deterministische Voranalyse von drei synthetischen Oracle-19c-AWR-Reports inklusive Alert Log sowie die optionale Ausführung in Claude Code.

Alle Beispieldaten unter `examples/` (`DEMODB`, Host `db-demo-01.example.invalid`, Snapshots `1001–1050`) sind zu 100 % erfunden und enthalten keine echten Personen-, Kunden- oder Produktionsdaten.

## Voraussetzungen

- Python 3.9 oder neuer (ausschließlich Standardbibliothek — kein `pip install` nötig)
- PowerShell 5.1+ (Windows) oder Bash (Linux/macOS)
- Optional für Schritt 4: Claude Code CLI im Repo-Verzeichnis

## Startbefehl (PowerShell, 1:1 ausführbar)

Im Repo-Wurzelverzeichnis ausführen:

```powershell
python scripts\validate_swarm.py; python scripts\extract_awr.py examples\awr_day1.html examples\awr_day2.html examples\awr_day3.html --alert-log examples\alert_sample.log; python -m unittest discover -s tests -v
```

Bash-Entsprechung:

```bash
python3 scripts/validate_swarm.py && python3 scripts/extract_awr.py examples/awr_day1.html examples/awr_day2.html examples/awr_day3.html --alert-log examples/alert_sample.log && python3 -m unittest discover -s tests -v
```

## Ablauf in 4 Schritten

### Schritt 1 — Frontmatter, Schema und Lizenzhinweise prüfen

```powershell
python scripts\validate_swarm.py
```

Erwartetes Ergebnis:
- `Skills geprueft: 1, Agents geprueft: 7`
- `OK: Alle Frontmatter-, Schema-, Lizenz- und Hygienepruefungen bestanden.` (Exit-Code `0`)

### Schritt 2 — Deterministische Voranalyse & beidseitige MAD-Anomalie-Erkennung

```powershell
python scripts\extract_awr.py examples\awr_day1.html examples\awr_day2.html examples\awr_day3.html --alert-log examples\alert_sample.log
```

Was dabei sichtbar wird:
- **Tag 1 & Tag 2 (`awr_day1.html`, `awr_day2.html`):** Normale Baseline (`awr-io`, `awr-sql`, `awr-memory` jeweils `OK`).
- **Tag 3 (`awr_day3.html`):** Incident-Triage schlägt gezielt an (`awr-waits: KRIT`, `awr-io: KRIT`, `awr-sql: KRIT`, `awr-memory: HOCH`).
- **Alert Log (`alert_sample.log`):** Separater Input liefert `ORA-01555` (2x), `ORA-01652` (2x) und `ORA-00060` (1x) → `awr-errors: HOCH`. Ohne `--alert-log` meldet der Vorparser ehrlich `awr-errors: NICHT_GEPRUEFT` statt falscher Entwarnung.
- **MAD-Trendanalyse (`n=3`):** Erkennt sowohl Aufwärts-Ausreißer (`db_time_s`, `log_file_sync_ms`, `db_file_sequential_read_ms` mit Richtung `UP`) als auch den Abwärts-Einbruch (`buffer_cache_hit_pct` mit Richtung `DOWN`).

Für maschinenlesbare Übergabe an den Orchestrator zusätzlich `--format json` verwenden:

```powershell
python scripts\extract_awr.py examples\awr_day3.html --alert-log examples\alert_sample.log --format json
```

### Schritt 3 — Unit-Tests ausführen

```powershell
python -m unittest discover -s tests -v
```

Alle Tests aus `tests/test_validate_swarm.py` und `tests/test_extract_awr.py` laufen ohne Fremdpakete und schließen mit `OK` ab.

### Schritt 4 — Optional: Ausführung des Agent-Swarms in Claude Code

Claude Code direkt im Repo-Wurzelverzeichnis öffnen (automatische Erkennung von `.claude/skills/awr-analyse/SKILL.md` und `.claude/agents/awr-*.md`) oder global kopieren:

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\.claude\skills\awr-analyse", "$HOME\.claude\agents" | Out-Null
Copy-Item ".\.claude\skills\awr-analyse\SKILL.md" "$HOME\.claude\skills\awr-analyse\SKILL.md" -Force
Copy-Item ".\.claude\agents\awr-*.md" "$HOME\.claude\agents\" -Force
```

Danach in Claude Code starten:

```text
/awr-analyse examples/awr_day1.html examples/awr_day2.html examples/awr_day3.html examples/alert_sample.log
```

## Bekannte Grenzen

- **Oracle-Lizenzpflicht:** AWR-Reports, `DBA_HIST_*`-Sichten und ASH erfordern in produktiven Datenbanken das **Oracle Diagnostics Pack** (`CONTROL_MANAGEMENT_PACK_ACCESS` mindestens `DIAGNOSTIC`). `DBMS_SQLTUNE` erfordert zusätzlich das **Oracle Tuning Pack** (`DIAGNOSTIC+TUNING`). Für Standard Edition 2 (SE2) oder EE ohne Management Packs ist **Statspack** zu verwenden.
- **HTML-Layout-Varianten:** `scripts/extract_awr.py` parst Standard-AWR-HTML-Tabellen (19c/23ai/26ai-Tabellenstruktur). Stark abweichende oder proprietär nachbearbeitete AWR-Exporte (z. B. reine Text-AWR-Reports) benötigen ggf. ergänzende Parser-Regeln.
- **Kleine Stichproben bei MAD:** Mit 3 Demo-Reports dient der modifizierte Z-Score als Frühwarnsignal (`small_sample_warning: true`); statistisch belastbare Baselines entstehen ab 5 oder mehr vergleichbaren Zeitfenstern.
- **Kein automatischer DB-Eingriff:** Alle von `awr-fix` erzeugten `ALTER SYSTEM`- oder Tuning-Vorschläge sind reine Empfehlungen und müssen vor Ausführung durch einen DBA geprüft werden.
