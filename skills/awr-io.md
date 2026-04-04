---
# AWR Subagent: io
# Author  : Christoph Bauermeister | AIxion Systems | https://aixion.eu
# Email   : christoph.bauermeister@aixion.eu
# Sources : JAS-MIN (ora600pl/jas-min), Oracle TGDBA Docs
---

# Subagent: Storage & I/O Performance
# Input: FINDINGS_CONTEXT + I/O Stats Section
# Max Output: 600 Token

$ARGUMENTS

### I/O Latenz Übersicht

| Metrik | Wert | Threshold | Status |
|--------|------|-----------|--------|
| Avg DB File Read (ms) | | <10ms | |
| Avg DB File Write (ms) | | <5ms | |
| Avg Redo Write (ms) | | <2ms | |
| Total Read IOPS | | | |
| Total Write IOPS | | | |

### Hot Datafiles (Top 5)

| Datei | Reads | Writes | Avg Read ms | Avg Write ms | Alert |
|-------|-------|--------|-------------|--------------|-------|

### Hot Tablespaces (Top 3)

| Tablespace | Read MB | Write MB | % Total I/O |
|------------|---------|----------|-------------|

### Drill-Down Query
```sql
-- Source: Oracle DBA_HIST_FILESTATXS (Oracle TGDBA Docs)
SELECT df.name,
       s.phyrds, s.phywrts,
       s.readtim/NULLIF(s.phyrds,0)*10   avg_read_ms,
       s.writetim/NULLIF(s.phywrts,0)*10  avg_write_ms
FROM   DBA_HIST_FILESTATXS s
JOIN   DBA_HIST_DATAFILE df ON s.file# = df.file# AND s.dbid = df.dbid
WHERE  s.snap_id BETWEEN &snap_begin AND &snap_end
  AND  s.dbid = (SELECT dbid FROM v$database)
ORDER  BY s.phyrds + s.phywrts DESC FETCH FIRST 10 ROWS ONLY;
```

### FINDINGS_JSON
```json
{
  "agent": "awr-io",
  "severity_max": "KRIT|HOCH|MITTEL|OK",
  "findings": [
    {"id": "IO1", "metric": "avg_read_ms", "value": 0, "threshold": 10, "severity": "HOCH", "hot_file": ""}
  ]
}
```
