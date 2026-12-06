# Oracle AWR Agent Swarm

**Automated Oracle AWR Report Analysis using AI Agent Coordination**

A Claude Code orchestrator skill (`.claude/skills/awr-analyse/SKILL.md`) and 7 specialized read-only subagents (`.claude/agents/awr-*.md`) that analyze Oracle AWR (Automatic Workload Repository) reports, optionally correlate separate Alert Log files, detect multi-report anomalies using two-sided MAD, and produce rollback-safe DBA remediation proposals.

Supported Oracle Database releases: **Oracle Database 19c, 23ai, and 26ai** (Single Instance, RAC, RAC One Node, CDB/PDB).

## Oracle Licensing Notice (Important)

Before generating AWR reports or running any SQL statements suggested by this swarm against a live Oracle database, verify your licensing and database parameters:

- **Oracle Diagnostics Pack** (Enterprise Edition option) is required for AWR reports, all `DBA_HIST_*` views (used in `awr-io`), and ASH (`V$ACTIVE_SESSION_HISTORY` / `DBA_HIST_ACTIVE_SESS_HISTORY`).
- **Oracle Tuning Pack** (Enterprise Edition option, requires Diagnostics Pack) is additionally required for `DBMS_SQLTUNE` / SQL Tuning Advisor (used in `awr-sql`).
- Check the database initialization parameter **`CONTROL_MANAGEMENT_PACK_ACCESS`** before executing AWR/Tuning queries:
  - `NONE`: Neither Diagnostics Pack nor Tuning Pack is enabled — do **not** run AWR/`DBA_HIST_*`/ASH/`DBMS_SQLTUNE` queries.
  - `DIAGNOSTIC`: Diagnostics Pack enabled (`awr-io` / AWR views allowed; `DBMS_SQLTUNE` **not** allowed).
  - `DIAGNOSTIC+TUNING`: Both Diagnostics Pack and Tuning Pack enabled.
  - Note: `CONTROL_MANAGEMENT_PACK_ACCESS` is a technical safeguard in the database and does not replace contractual license compliance verification.
- **Standard Edition 2 (SE2) / EE without Management Packs:** Use **Oracle Statspack** (`PERFSTAT`) instead of AWR. Alert log queries via `GV$DIAG_ALERT_EXT` / `V$DIAG_ALERT_EXT` and `ADRCI` (used in `awr-errors`) do **not** require Diagnostics Pack or Tuning Pack.

## Architecture

```
.claude/
├── skills/
│   └── awr-analyse/
│       └── SKILL.md       — Orchestrator (Triage, Dispatch, Merge)
└── agents/
    ├── awr-errors.md      — ORA-Errors from separate Alert Log / GV$DIAG_ALERT_EXT (not in AWR)
    ├── awr-waits.md       — Top Foreground & RAC Global Cache Wait Events
    ├── awr-io.md          — Storage & I/O Latency + restart-safe DBA_HIST_FILESTATXS delta SQL
    ├── awr-sql.md         — Top SQL + CLOB-safe, AWR-snapshot-bound DBMS_SQLTUNE
    ├── awr-memory.md      — SGA / PGA / Instance Efficiency (advisor-backed, no BCHR antipattern)
    ├── awr-trend.md       — Multi-Report Trend Analysis (two-sided MAD anomaly detection)
    └── awr-fix.md         — Remediation Guide (GV$PARAMETER, SPFILE backup, rollback, human-in-the-loop)

scripts/
├── extract_awr.py         — Deterministic offline AWR HTML extractor + Alert Log parser + MAD detector (stdlib)
└── validate_swarm.py      — Frontmatter, FINDINGS_JSON schema, license notice, and hygiene validator (stdlib)

examples/
├── awr_day1.html .. awr_day3.html  — Synthetic Oracle 19c AWR demo reports (no real data)
└── alert_sample.log                — Synthetic Oracle 19c Alert Log excerpt
```

## How It Works

1. **Pre-parse (optional, recommended for large HTML reports)** — Run `python scripts/extract_awr.py` offline to extract compact tables and compute exact two-sided MAD anomalies without sending multi-MB raw HTML to the LLM.
2. **Triage** — The orchestrator scans the extracted metrics and classifies each domain (`KRIT` / `HOCH` / `MITTEL` / `OK` / `NICHT_GEPRUEFT`).
3. **Dispatch** — Active subagents (`KRIT`, `HOCH`, `MITTEL`) run in parallel with read-only tool permissions (`tools: ["Read", "Grep", "Glob"]`), each receiving only its relevant section.
4. **Merge** — Findings (`FINDINGS_JSON` with consistent `fix_needed` boolean) are passed to `awr-fix`.
5. **Output** — Structured DBA remediation guide with `GV$PARAMETER` checks, `CREATE PFILE FROM SPFILE` backup, `SID`/`CONTAINER` scope, verification, and rollback. All SQL statements require DBA review before execution (human-in-the-loop).

## Key Features

- **Deterministic pre-parsing & offline validation**: Python 3.9+ stdlib only (`scripts/extract_awr.py`, `scripts/validate_swarm.py`)
- **Threshold-based severity**: `KRIT` / `HOCH` / `MITTEL` / `OK` / `NICHT_GEPRUEFT`
- **RAC & CDB aware**: Includes Global Cache wait events (`gc *`), `GV$PARAMETER`, `INSTANCE_NUMBER`, `CON_ID`, and `creation_change#`
- **Two-sided MAD trend detection**: Modified Z-score (`|M_i| > 3.5`) detects both upward spikes (e.g., DB Time, latency) and downward drops (e.g., Buffer Cache Hit %)
- **Prompt-injection aware**: Report and alert log contents are treated strictly as untrusted data; `SQL_ID` values are validated against `^[0-9a-z]{13}$`
- **Maintenance window & rollback flags**: Every parameter proposal distinguishes `ISSYS_MODIFIABLE` (`IMMEDIATE`/`DEFERRED`/`FALSE`) and provides an explicit rollback (`SET` or `RESET`)

## Installation (Current Claude Code Standard)

### Option 1: Project-level Auto-Discovery (recommended for trying out)

Clone the repository and start Claude Code directly inside the repository root. Claude Code discovers project skills in `.claude/skills/<name>/SKILL.md` and subagents in `.claude/agents/<name>.md`:

```bash
git clone https://github.com/AIxion-Systems/oracle-awr-agent-swarm.git
cd oracle-awr-agent-swarm
```

### Option 2: User-global Installation (`~/.claude/`)

**Bash (Linux / macOS / Git Bash):**

```bash
mkdir -p ~/.claude/skills/awr-analyse ~/.claude/agents
cp .claude/skills/awr-analyse/SKILL.md ~/.claude/skills/awr-analyse/SKILL.md
cp .claude/agents/awr-*.md ~/.claude/agents/
```

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\.claude\skills\awr-analyse", "$HOME\.claude\agents" | Out-Null
Copy-Item ".\.claude\skills\awr-analyse\SKILL.md" "$HOME\.claude\skills\awr-analyse\SKILL.md" -Force
Copy-Item ".\.claude\agents\awr-*.md" "$HOME\.claude\agents\" -Force
```

**Notes on Claude Code Frontmatter & Compatibility:**
- `.claude/skills/awr-analyse/SKILL.md` intentionally uses only the documented core skill frontmatter fields (`name`, `description`).
- `.claude/agents/awr-*.md` use the documented subagent fields (`name`, `description`, `model: inherit`, `tools: ["Read", "Grep", "Glob"]`).
- Legacy `~/.claude/commands/` installations from earlier versions of this repository are superseded by `.claude/skills/` and `.claude/agents/`. Exact enforcement of optional `allowed-tools` in `SKILL.md` and legacy `~/.claude/commands/` fallback behavior can vary across Claude Code versions and was not live-verified against every CLI release; therefore read-only tool restrictions are placed on `.claude/agents/*.md` and combined with explicit human-in-the-loop rules.

### Usage

See [DEMO.md](DEMO.md) for a complete step-by-step live demo using the synthetic 19c reports in `examples/`.

In Claude Code:

```
/awr-analyse examples/awr_day3.html examples/alert_sample.log
```

Or for multi-report trend analysis:

```
/awr-analyse examples/awr_day1.html examples/awr_day2.html examples/awr_day3.html examples/alert_sample.log
```

### Offline Validation & Tests

```bash
python scripts/validate_swarm.py
python scripts/extract_awr.py examples/awr_day1.html examples/awr_day2.html examples/awr_day3.html --alert-log examples/alert_sample.log
python -m unittest discover -s tests -v
```

## Thresholds Reference

| Metric / Wait Event | MITTEL | HOCH | KRIT |
|---------------------|--------|------|------|
| `db file sequential read` | — | > 10 ms | > 20 ms |
| `db file scattered read` | — | > 20 ms | > 40 ms |
| `direct path read` / `direct path read temp` | — | > 10 ms | > 25 ms |
| `log file sync` | — | > 5 ms | > 15 ms |
| `log file parallel write` / Avg Redo Write | — | > 2 ms | > 10 ms |
| `buffer busy waits` | — | > 1 % DB Time | > 5 % DB Time |
| `latch: cache buffers chains` | — | > 0.1 % DB Time | > 1 % DB Time |
| `enq: TX - row lock contention` | — | > 0.5 % DB Time | > 2 % DB Time |
| `enq: SQ - contention` | — | > 0.5 % DB Time | — |
| `DB CPU` | > 60 % DB Time | > 85 % DB Time | — |
| `gc cr block busy` / `gc buffer busy acquire/release` (RAC) | — | > 1 % DB Time | > 5 % DB Time |
| `gc current/cr block 2-way` (RAC) | — | > 2 ms | > 5 ms |
| `gc current/cr block 3-way` (RAC) | — | > 3 ms | > 8 ms |
| Avg DB File Read | — | > 10 ms | > 20 ms |
| Avg DB File Write | — | > 5 ms | > 15 ms |
| Buffer Cache Hit % | Secondary indicator (< 95 % — verify via Wait Events & SGA Advisor) | — | — |
| Library Cache Hit % / Latch Hit % | < 99 % | — | — |
| Soft Parse % / In-memory Sort % | < 95 % | — | — |
| Execute to Parse % | < 80 % | — | — |
| SGA/PGA Advisor Est DB Time Gain | — | > 5 % | — |
| SQL Avg Exec Time | — | — | > 10 s |
| SQL Buffer Gets / Exec | — | > 100,000 | — |
| SQL Disk Reads / Exec | — | > 10,000 | — |
| Hard Parses | > 100 / min | — | — |

## Credits & Sources

- **JAS-MIN** by ora600.pl — Inspiration for MAD anomaly detection
- **Oracle Database Documentation** — Performance Tuning Guide, AWR, ADR, and `DBMS_SQLTUNE` reference
- **Anthropic Claude Code** — Skill and subagent orchestration

## Author

**Christoph Bauermeister**
Oracle DBA | AI Engineer | Founder of [AIxion Systems](https://aixion.eu)

20+ years Oracle expertise. Building AI agents that understand databases.

## License

MIT License — use freely, attribution appreciated.
