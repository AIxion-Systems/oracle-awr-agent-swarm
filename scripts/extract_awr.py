#!/usr/bin/env python3
"""Deterministic Oracle AWR HTML extractor, alert log parser, and two-sided MAD trend detector.

Uses only the Python standard library (Python 3.9+). No database connection required.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SQL_ID_RE = re.compile(r"^[0-9a-z]{13}$")
ORA_CODE_RE = re.compile(r"\b(ORA-\d{5})\b")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}")
NUM_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")

SEVERITY_RANK = {
    "NICHT_GEPRUEFT": 0,
    "OK": 1,
    "MITTEL": 2,
    "HOCH": 3,
    "KRIT": 4,
}

CRIT_ORA = {"ORA-00600", "ORA-07445", "ORA-00257", "ORA-01578", "ORA-04031", "ORA-00020"}
HIGH_ORA = {"ORA-01555", "ORA-00060", "ORA-01652", "ORA-01653", "ORA-01654", "ORA-04036"}


def max_severity(*levels: str) -> str:
    best = "OK"
    for lvl in levels:
        if SEVERITY_RANK.get(lvl, 0) > SEVERITY_RANK.get(best, 0):
            best = lvl
    return best


def _to_float(val: str | None) -> float | None:
    if not val:
        return None
    match = NUM_RE.search(val)
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


def _to_int(val: str | None) -> int | None:
    fval = _to_float(val)
    return int(round(fval)) if fval is not None else None


class _TableParser(HTMLParser):
    """Extract all HTML tables with their summary attribute and nearest heading."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[dict[str, Any]] = []
        self._heading_tag: str | None = None
        self._heading_buf: list[str] = []
        self._last_heading: str = ""
        self._in_table = False
        self._current_summary = ""
        self._current_rows: list[list[str]] = []
        self._current_row: list[str] | None = None
        self._in_cell = False
        self._cell_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag in {"h1", "h2", "h3", "h4"}:
            self._heading_tag = tag
            self._heading_buf = []
        elif tag == "table":
            self._in_table = True
            self._current_summary = attr_map.get("summary", "").strip()
            self._current_rows = []
        elif self._in_table and tag == "tr":
            self._current_row = []
        elif self._in_table and tag in {"td", "th"}:
            self._in_cell = True
            self._cell_buf = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._heading_tag == tag:
            heading = " ".join("".join(self._heading_buf).split())
            if heading:
                self._last_heading = heading
            self._heading_tag = None
            self._heading_buf = []
        elif self._in_table and tag in {"td", "th"} and self._in_cell:
            cell = " ".join("".join(self._cell_buf).split())
            if self._current_row is not None:
                self._current_row.append(cell)
            self._in_cell = False
            self._cell_buf = []
        elif self._in_table and tag == "tr" and self._current_row is not None:
            if any(c != "" for c in self._current_row):
                self._current_rows.append(self._current_row)
            self._current_row = None
        elif self._in_table and tag == "table":
            self.tables.append(
                {
                    "heading": self._last_heading,
                    "summary": self._current_summary,
                    "rows": self._current_rows,
                }
            )
            self._in_table = False
            self._current_summary = ""
            self._current_rows = []

    def handle_data(self, data: str) -> None:
        if self._heading_tag:
            self._heading_buf.append(data)
        if self._in_cell:
            self._cell_buf.append(data)


def _table_to_dicts(rows: list[list[str]]) -> list[dict[str, str]]:
    if len(rows) < 2:
        return []
    headers = [h.strip() for h in rows[0]]
    out: list[dict[str, str]] = []
    for row in rows[1:]:
        if len(row) < len(headers):
            row = row + [""] * (len(headers) - len(row))
        out.append({headers[i]: row[i].strip() for i in range(len(headers))})
    return out


def _classify_wait(event: str, avg_ms: float | None, pct_db_time: float | None) -> str:
    ev = event.strip()
    ms = avg_ms if avg_ms is not None else 0.0
    pct = pct_db_time if pct_db_time is not None else 0.0

    if ev == "db file sequential read":
        return "KRIT" if ms > 20 else ("HOCH" if ms > 10 else "OK")
    if ev == "db file scattered read":
        return "KRIT" if ms > 40 else ("HOCH" if ms > 20 else "OK")
    if ev in {"direct path read", "direct path read temp"}:
        return "KRIT" if ms > 25 else ("HOCH" if ms > 10 else "OK")
    if ev == "log file sync":
        return "KRIT" if ms > 15 else ("HOCH" if ms > 5 else "OK")
    if ev == "log file parallel write":
        return "KRIT" if ms > 10 else ("HOCH" if ms > 2 else "OK")
    if ev == "buffer busy waits":
        return "KRIT" if pct > 5.0 else ("HOCH" if pct > 1.0 else "OK")
    if ev == "latch: cache buffers chains":
        return "KRIT" if pct > 1.0 else ("HOCH" if pct > 0.1 else "OK")
    if ev == "enq: TX - row lock contention":
        return "KRIT" if pct > 2.0 else ("HOCH" if pct > 0.5 else "OK")
    if ev == "enq: SQ - contention":
        return "HOCH" if pct > 0.5 else "OK"
    if ev in {"gc cr block busy", "gc buffer busy acquire", "gc buffer busy release"}:
        return "KRIT" if pct > 5.0 else ("HOCH" if pct > 1.0 else "OK")
    if ev in {"gc current block 2-way", "gc cr block 2-way"}:
        return "KRIT" if ms > 5.0 else ("HOCH" if ms > 2.0 else "OK")
    if ev in {"gc current block 3-way", "gc cr block 3-way"}:
        return "KRIT" if ms > 8.0 else ("HOCH" if ms > 3.0 else "OK")
    if ev == "DB CPU":
        return "HOCH" if pct > 85.0 else ("MITTEL" if pct > 60.0 else "OK")
    return "OK"


def extract_awr_html(path: Path) -> dict[str, Any]:
    """Parse an Oracle AWR HTML report into a compact structured dictionary."""
    parser = _TableParser()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))

    meta: dict[str, Any] = {"file": path.name}
    efficiency: dict[str, float] = {}
    top_waits: list[dict[str, Any]] = []
    tablespace_io: list[dict[str, Any]] = []
    file_io: list[dict[str, Any]] = []
    sql_elapsed: list[dict[str, Any]] = []
    sql_gets: list[dict[str, Any]] = []
    sql_reads: list[dict[str, Any]] = []
    sga_advisory: list[dict[str, Any]] = []

    for tbl in parser.tables:
        heading = tbl["heading"].lower()
        summary = tbl["summary"].lower()
        rows = tbl["rows"]
        if not rows:
            continue

        if "database instance information" in summary or (
            rows[0] and "DB Name" in rows[0] and "DB Id" in rows[0]
        ):
            recs = _table_to_dicts(rows)
            if recs:
                r = recs[0]
                meta.update(
                    {
                        "db_name": r.get("DB Name", ""),
                        "db_id": r.get("DB Id", ""),
                        "instance": r.get("Instance", ""),
                        "inst_num": _to_int(r.get("Inst num")),
                        "startup_time": r.get("Startup Time", ""),
                        "release": r.get("Release", ""),
                        "rac": r.get("RAC", ""),
                        "cdb": r.get("CDB", ""),
                    }
                )
        elif "host information" in summary or (rows[0] and "Host Name" in rows[0]):
            recs = _table_to_dicts(rows)
            if recs:
                meta["host"] = recs[0].get("Host Name", "")
                meta["platform"] = recs[0].get("Platform", "")
        elif "snapshot information" in summary or any(
            r and r[0].startswith("Begin Snap") for r in rows
        ):
            for r in rows:
                label = r[0].strip().lower() if r else ""
                if label.startswith("begin snap") and len(r) >= 3:
                    meta["snap_begin"] = _to_int(r[1])
                    meta["begin_time"] = r[2]
                elif label.startswith("end snap") and len(r) >= 3:
                    meta["snap_end"] = _to_int(r[1])
                    meta["end_time"] = r[2]
                elif label.startswith("elapsed") and len(r) >= 3:
                    meta["elapsed_min"] = _to_float(r[2])
                elif label.startswith("db time") and len(r) >= 3:
                    mins = _to_float(r[2])
                    if mins is not None:
                        meta["db_time_s"] = round(mins * 60.0, 2)
        elif "instance efficiency" in summary or "instance efficiency" in heading:
            for r in rows:
                for idx in range(0, len(r) - 1, 2):
                    key = " ".join(r[idx].replace(":", "").split()).lower()
                    val = _to_float(r[idx + 1])
                    if val is None:
                        continue
                    if "buffer hit" in key:
                        efficiency["buffer_cache_hit_pct"] = val
                    elif "library hit" in key:
                        efficiency["library_cache_hit_pct"] = val
                    elif "soft parse" in key:
                        efficiency["soft_parse_pct"] = val
                    elif "execute to parse" in key:
                        efficiency["execute_to_parse_pct"] = val
                    elif "in-memory sort" in key:
                        efficiency["in_memory_sort_pct"] = val
                    elif "latch hit" in key:
                        efficiency["latch_hit_pct"] = val
        elif "foreground events" in summary or "foreground events" in heading:
            for r in _table_to_dicts(rows):
                event = r.get("Event", "")
                if not event:
                    continue
                avg_ms = _to_float(r.get("Avg Wait (ms)"))
                pct = _to_float(r.get("% DB time"))
                top_waits.append(
                    {
                        "event": event,
                        "waits": _to_int(r.get("Waits")),
                        "time_s": _to_float(r.get("Total Wait Time (sec)")),
                        "avg_wait_ms": avg_ms,
                        "pct_db_time": pct,
                        "wait_class": r.get("Wait Class", ""),
                        "severity": _classify_wait(event, avg_ms, pct),
                    }
                )
        elif "tablespace io" in summary or "tablespace io" in heading:
            for r in _table_to_dicts(rows):
                tablespace_io.append(
                    {
                        "tablespace": r.get("Tablespace", ""),
                        "reads": _to_int(r.get("Reads")),
                        "avg_read_ms": _to_float(r.get("Av Rd(ms)")),
                        "writes": _to_int(r.get("Writes")),
                    }
                )
        elif "file io" in summary or "file io" in heading:
            for r in _table_to_dicts(rows):
                file_io.append(
                    {
                        "tablespace": r.get("Tablespace", ""),
                        "filename": r.get("Filename", ""),
                        "reads": _to_int(r.get("Reads")),
                        "avg_read_ms": _to_float(r.get("Av Rd(ms)")),
                        "writes": _to_int(r.get("Writes")),
                    }
                )
        elif "elapsed time" in summary or "ordered by elapsed time" in heading:
            for r in _table_to_dicts(rows):
                sql_id = r.get("SQL Id", "").strip()
                avg_s = _to_float(r.get("Elapsed Time per Exec (s)"))
                sql_elapsed.append(
                    {
                        "sql_id": sql_id,
                        "sql_id_valid": bool(SQL_ID_RE.match(sql_id)),
                        "elapsed_s": _to_float(r.get("Elapsed Time (s)")),
                        "executions": _to_int(r.get("Executions")),
                        "avg_exec_s": avg_s,
                        "pct_total": _to_float(r.get("%Total")),
                        "severity": "KRIT" if (avg_s or 0.0) > 10.0 else "OK",
                    }
                )
        elif "buffer gets" in summary or "ordered by gets" in heading:
            for r in _table_to_dicts(rows):
                sql_id = r.get("SQL Id", "").strip()
                gets_per_exec = _to_float(r.get("Gets per Exec"))
                sql_gets.append(
                    {
                        "sql_id": sql_id,
                        "sql_id_valid": bool(SQL_ID_RE.match(sql_id)),
                        "buffer_gets": _to_int(r.get("Buffer Gets")),
                        "executions": _to_int(r.get("Executions")),
                        "gets_per_exec": gets_per_exec,
                        "severity": "HOCH" if (gets_per_exec or 0.0) > 100000.0 else "OK",
                    }
                )
        elif "physical reads" in summary or "ordered by reads" in heading:
            for r in _table_to_dicts(rows):
                sql_id = r.get("SQL Id", "").strip()
                reads_per_exec = _to_float(r.get("Reads per Exec"))
                sql_reads.append(
                    {
                        "sql_id": sql_id,
                        "sql_id_valid": bool(SQL_ID_RE.match(sql_id)),
                        "physical_reads": _to_int(r.get("Physical Reads")),
                        "executions": _to_int(r.get("Executions")),
                        "reads_per_exec": reads_per_exec,
                        "severity": "HOCH" if (reads_per_exec or 0.0) > 10000.0 else "OK",
                    }
                )
        elif "sga target advisory" in summary or "sga target advisory" in heading:
            for r in _table_to_dicts(rows):
                sga_advisory.append(
                    {
                        "sga_mb": _to_int(r.get("SGA Target Size (M)")),
                        "size_factor": _to_float(r.get("SGA Size Factor")),
                        "est_db_time_s": _to_float(r.get("Est DB Time (s)")),
                        "est_phys_reads": _to_int(r.get("Est Physical Reads")),
                    }
                )

    # Triage summary per subagent
    wait_sev = max_severity(*(w["severity"] for w in top_waits)) if top_waits else "OK"

    io_sevs = []
    for f in file_io:
        ms = f.get("avg_read_ms") or 0.0
        io_sevs.append("KRIT" if ms > 20 else ("HOCH" if ms > 10 else "OK"))
    io_sev = max_severity(*io_sevs) if io_sevs else "OK"

    sql_sevs = (
        [s["severity"] for s in sql_elapsed]
        + [s["severity"] for s in sql_gets]
        + [s["severity"] for s in sql_reads]
    )
    sql_sev = max_severity(*sql_sevs) if sql_sevs else "OK"

    mem_sev = "OK"
    base_sga = next((a for a in sga_advisory if a.get("size_factor") == 1.0), None)
    sga_best_gain_pct = 0.0
    if base_sga and base_sga.get("est_db_time_s"):
        base_time = base_sga["est_db_time_s"]
        for row in sga_advisory:
            if (row.get("size_factor") or 0.0) > 1.0 and row.get("est_db_time_s"):
                gain = (base_time - row["est_db_time_s"]) / base_time * 100.0
                if gain > sga_best_gain_pct:
                    sga_best_gain_pct = round(gain, 2)
    if sga_best_gain_pct > 5.0:
        mem_sev = "HOCH"
    elif (
        (efficiency.get("library_cache_hit_pct") or 100.0) < 99.0
        or (efficiency.get("soft_parse_pct") or 100.0) < 95.0
        or (efficiency.get("in_memory_sort_pct") or 100.0) < 95.0
    ):
        mem_sev = "MITTEL"

    triage = {
        "awr-errors": "NICHT_GEPRUEFT",
        "awr-waits": wait_sev,
        "awr-io": io_sev,
        "awr-sql": sql_sev,
        "awr-memory": mem_sev,
    }

    return {
        "metadata": meta,
        "efficiency": efficiency,
        "top_waits": top_waits,
        "tablespace_io": tablespace_io,
        "file_io": file_io,
        "sql_elapsed": sql_elapsed,
        "sql_gets": sql_gets,
        "sql_reads": sql_reads,
        "sga_advisory": sga_advisory,
        "sga_best_gain_pct": sga_best_gain_pct,
        "triage": triage,
    }


def parse_alert_log(path: Path) -> dict[str, Any]:
    """Parse ORA-XXXXX occurrences from a separate Oracle alert log file."""
    counts: dict[str, dict[str, Any]] = {}
    current_ts = ""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if TS_RE.match(stripped):
            current_ts = stripped
            continue
        match = ORA_CODE_RE.search(stripped)
        if not match:
            continue
        code = match.group(1)
        if code not in counts:
            sev = "KRIT" if code in CRIT_ORA else ("HOCH" if code in HIGH_ORA else "MITTEL")
            counts[code] = {
                "code": code,
                "count": 0,
                "first_seen": current_ts,
                "last_seen": current_ts,
                "sample": stripped[:140],
                "severity": sev,
                "fix_needed": sev in {"KRIT", "HOCH"},
            }
        counts[code]["count"] += 1
        if current_ts:
            counts[code]["last_seen"] = current_ts

    entries = sorted(counts.values(), key=lambda x: (-SEVERITY_RANK[x["severity"]], -x["count"]))
    sev_max = max_severity(*(e["severity"] for e in entries)) if entries else "OK"
    return {
        "file": path.name,
        "alert_log_provided": True,
        "severity_max": sev_max,
        "ora_errors": entries,
    }


def detect_mad_anomalies(
    values: list[float],
    labels: list[str],
    threshold: float = 3.5,
    is_percent: bool = False,
) -> dict[str, Any]:
    """Two-sided MAD anomaly detection (Iglewicz & Hoaglin) with MAD=0 fallback."""
    if len(values) != len(labels):
        raise ValueError("values and labels must have the same length")
    if len(values) < 3:
        return {
            "median": statistics.median(values) if values else None,
            "mad": None,
            "small_sample_warning": True,
            "anomalies": [],
        }

    med = statistics.median(values)
    abs_devs = [abs(v - med) for v in values]
    mad = statistics.median(abs_devs)
    anomalies: list[dict[str, Any]] = []

    for val, label in zip(values, labels):
        diff = val - med
        if mad > 0:
            mod_z = 0.6745 * diff / mad
            if abs(mod_z) > threshold:
                anomalies.append(
                    {
                        "report": label,
                        "value": round(val, 3),
                        "median": round(med, 3),
                        "mad": round(mad, 3),
                        "modified_z": round(mod_z, 2),
                        "direction": "UP" if diff > 0 else "DOWN",
                        "method": "MAD",
                    }
                )
        else:
            # MAD == 0 fallback (e.g., constant baseline with a single outlier)
            if diff == 0:
                continue
            triggered = (
                abs(diff) > 5.0
                if is_percent
                else (abs(diff) / max(abs(med), 1e-9) > 0.15)
            )
            if triggered:
                anomalies.append(
                    {
                        "report": label,
                        "value": round(val, 3),
                        "median": round(med, 3),
                        "mad": 0.0,
                        "modified_z": None,
                        "direction": "UP" if diff > 0 else "DOWN",
                        "method": "MAD_ZERO_FALLBACK",
                    }
                )

    return {
        "median": round(med, 3),
        "mad": round(mad, 3),
        "small_sample_warning": len(values) < 5,
        "anomalies": anomalies,
    }


def compute_trend(reports: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute two-sided MAD trend analysis across multiple extracted AWR reports."""
    labels = [r["metadata"]["file"] for r in reports]
    metric_specs = [
        ("db_time_s", False, lambda r: r["metadata"].get("db_time_s")),
        ("buffer_cache_hit_pct", True, lambda r: r["efficiency"].get("buffer_cache_hit_pct")),
        (
            "db_file_sequential_read_ms",
            False,
            lambda r: next(
                (w["avg_wait_ms"] for w in r["top_waits"] if w["event"] == "db file sequential read"),
                None,
            ),
        ),
        (
            "log_file_sync_ms",
            False,
            lambda r: next(
                (w["avg_wait_ms"] for w in r["top_waits"] if w["event"] == "log file sync"),
                None,
            ),
        ),
    ]

    metrics_out: dict[str, Any] = {}
    all_anomalies: list[dict[str, Any]] = []
    for name, is_pct, getter in metric_specs:
        paired = [(lbl, getter(rep)) for lbl, rep in zip(labels, reports)]
        valid = [(lbl, float(v)) for lbl, v in paired if v is not None]
        if len(valid) < 3:
            continue
        v_labels = [lbl for lbl, _ in valid]
        v_vals = [v for _, v in valid]
        res = detect_mad_anomalies(v_vals, v_labels, is_percent=is_pct)
        res["values"] = dict(valid)
        metrics_out[name] = res
        for anom in res["anomalies"]:
            all_anomalies.append({"metric": name, **anom})

    return {
        "sample_size": len(reports),
        "small_sample_warning": len(reports) < 5,
        "metrics": metrics_out,
        "anomalies": all_anomalies,
    }


def format_markdown(bundle: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# AWR Voranalyse (scripts/extract_awr.py)")
    lines.append("")
    lines.append(
        "Lizenzhinweis: AWR-Reports setzen das Oracle Diagnostics Pack voraus "
        "(CONTROL_MANAGEMENT_PACK_ACCESS >= DIAGNOSTIC). DBMS_SQLTUNE erfordert zusaetzlich das Tuning Pack."
    )
    lines.append("")

    for rep in bundle["reports"]:
        m = rep["metadata"]
        lines.append(
            f"## Report: {m['file']} — DB {m.get('db_name', '?')} ({m.get('release', '?')}, "
            f"RAC={m.get('rac', '?')}, CDB={m.get('cdb', '?')}, Snaps {m.get('snap_begin')}-{m.get('snap_end')})"
        )
        lines.append(f"- DB Time: {m.get('db_time_s')} s | Buffer Cache Hit: {rep['efficiency'].get('buffer_cache_hit_pct')} %")
        lines.append("- Triage:")
        for agent, sev in rep["triage"].items():
            lines.append(f"  - `{agent}`: **{sev}**")
        lines.append("")

    if bundle.get("alert_log"):
        al = bundle["alert_log"]
        lines.append(f"## Alert Log: {al['file']} (Max Schwere: {al['severity_max']})")
        for err in al["ora_errors"]:
            lines.append(f"- `{err['code']}` ({err['severity']}): {err['count']}x — {err['sample']}")
        lines.append("")

    if bundle.get("trend"):
        tr = bundle["trend"]
        lines.append(f"## MAD-Trendanalyse (n={tr['sample_size']})")
        if tr["small_sample_warning"]:
            lines.append("- Hinweis: kleine Stichprobe (n < 5) — MAD dient als Fruehwarnsignal.")
        if not tr["anomalies"]:
            lines.append("- Keine Ausreisser erkannt.")
        else:
            for a in tr["anomalies"]:
                lines.append(
                    f"- [AUSREISSER {a['direction']}] `{a['metric']}` in `{a['report']}`: "
                    f"Wert={a['value']} (Median={a['median']}, MAD={a['mad']}, Mod.Z={a['modified_z']})"
                )
        lines.append("")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Extract key sections from Oracle AWR HTML reports and run two-sided MAD trend analysis."
    )
    parser.add_argument("reports", nargs="+", type=Path, help="One or more AWR HTML report files")
    parser.add_argument(
        "--alert-log",
        type=Path,
        default=None,
        help="Optional separate Oracle alert log file (AWR does not contain alert logs)",
    )
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    args = parser.parse_args(argv)

    extracted = [extract_awr_html(p) for p in args.reports]
    alert_data = parse_alert_log(args.alert_log) if args.alert_log else None
    if alert_data is not None:
        alert_dates = {
            e["first_seen"][:10]
            for e in alert_data["ora_errors"]
            if len(e.get("first_seen", "")) >= 10
        }
        month_map = {
            "Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04",
            "May": "05", "Jun": "06", "Jul": "07", "Aug": "08",
            "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12",
        }
        for rep in extracted:
            bt = rep["metadata"].get("begin_time", "")
            m = re.match(r"^(\d{2})-([A-Za-z]{3})-(\d{2})\b", bt)
            rep_date = (
                f"20{m.group(3)}-{month_map.get(m.group(2), '00')}-{m.group(1)}"
                if m
                else ""
            )
            if not alert_dates or (rep_date and rep_date in alert_dates):
                rep["triage"]["awr-errors"] = alert_data["severity_max"]

    trend = compute_trend(extracted) if len(extracted) >= 3 else None
    bundle = {
        "reports": extracted,
        "alert_log": alert_data,
        "trend": trend,
    }

    if args.format == "json":
        print(json.dumps(bundle, indent=2, ensure_ascii=False))
    else:
        print(format_markdown(bundle))
    return 0


if __name__ == "__main__":
    sys.exit(main())
