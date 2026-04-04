# Oracle AWR Agent Swarm

**Automated Oracle AWR Report Analysis using AI Agent Coordination**

A set of 8 specialized Claude Code skills that work together as an agent swarm to analyze Oracle AWR (Automatic Workload Repository) reports. The orchestrator triages the report, dispatches parallel subagents, and merges findings into actionable remediation steps.

## Architecture

```
awr-analyse (Orchestrator)
  ├── awr-errors    — ORA-Errors & Alert Log
  ├── awr-waits     — Top Wait Events (with thresholds)
  ├── awr-io        — Storage & I/O Performance
  ├── awr-sql       — SQL Resource Analysis + Tuning Advisor
  ├── awr-memory    — SGA / PGA / Instance Efficiency
  ├── awr-trend     — Multi-Report Trend Analysis (MAD anomaly detection)
  └── awr-fix       — Remediation Guide (step-by-step SQL)
```

## How It Works

1. **Triage** — The orchestrator scans the AWR report and identifies active problem areas
2. **Dispatch** — Subagents are launched in parallel, each receiving only their relevant section
3. **Analysis** — Each subagent evaluates metrics against Oracle best-practice thresholds
4. **Merge** — Findings are consolidated and passed to the fix agent
5. **Output** — Structured remediation guide with backup, action, verification, and rollback steps

## Key Features

- **Token-efficient**: Triage 300T, per subagent 600T, total output max 2000T
- **Threshold-based severity**: KRIT / HOCH / MITTEL / OK for every metric
- **RAC & CDB aware**: Handles clustered and container database architectures
- **Maintenance window flags**: Every fix clearly marks if downtime is required
- **Rollback included**: Every change comes with a rollback command
- **Multi-report trends**: Anomaly detection using MAD algorithm (inspired by JAS-MIN)
- **No prose**: Output is tables and code blocks only — designed for DBAs, not managers

## Installation

### Claude Code (CLI / Desktop / VS Code / JetBrains)

Copy the skill files into your Claude Code commands directory:

```bash
# Clone this repo
git clone https://github.com/AIxion-Systems/oracle-awr-agent-swarm.git

# Copy skills to Claude Code
cp oracle-awr-agent-swarm/skills/*.md ~/.claude/commands/
```

### Usage

In Claude Code, run:

```
/awr-analyse <path-to-awr-report.html>
```

Or for trend analysis with multiple reports:

```
/awr-analyse report1.html report2.html report3.html
```

## Thresholds Reference

| Metric | HOCH | KRIT |
|--------|------|------|
| db file sequential read | > 10ms | > 20ms |
| log file sync | > 5ms | > 15ms |
| buffer busy waits | > 1% DB Time | — |
| Buffer Cache Hit | < 95% | — |
| Library Cache Hit | < 99% | — |
| Avg DB File Read | > 10ms | — |
| Avg Redo Write | > 2ms | — |
| SQL Avg Exec | — | > 10s |
| Buffer Gets/Exec | > 100k | — |

## Credits & Sources

- **JAS-MIN** by ora600.pl — MAD anomaly detection methodology
- **Oracle TGDBA Docs** — Threshold best practices
- **Anthropic Claude Code** — Agent orchestration framework

## Author

**Christoph Bauermeister**
Oracle DBA | AI Engineer | Founder of [AIxion Systems](https://aixion.eu)

20+ years Oracle expertise. Building AI agents that understand databases.

## License

MIT License — use freely, attribution appreciated.
