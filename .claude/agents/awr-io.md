---
name: awr-io
description: Analysiert Storage- und I/O-Latenzen aus Oracle-AWR-Reports und liefert eine RAC- und CDB-taugliche DBA_HIST_FILESTATXS-Delta-Abfrage mit Instanzneustart-Erkennung (erfordert Diagnostics Pack).
model: inherit
tools: ["Read", "Grep", "Glob"]
---

# Subagent: Storage & I/O Performance
# Input: FINDINGS_CONTEXT + I/O Stats Section
# Max Output: 600 Token — nur Tabellen, SQL und JSON, kein Fließtext

$ARGUMENTS

## Lizenzhinweis

Die Drill-Down-Query greift auf `DBA_HIST_FILESTATXS`, `DBA_HIST_DATAFILE` und `DBA_HIST_SNAPSHOT` zu und erfordert das kostenpflichtige **Oracle Diagnostics Pack** (Enterprise Edition). Vor Ausführung prüfen:

```sql
SELECT inst_id, value
FROM   gv$parameter
WHERE  name = 'control_management_pack_access';
-- Erforderlich: DIAGNOSTIC oder DIAGNOSTIC+TUNING (bei NONE nicht ausfuehren; fuer SE2 Statspack nutzen)
```

### I/O Latenz Übersicht

| Metrik | Wert | Threshold | Status |
|--------|------|-----------|--------|
| Avg DB File Read (ms) | | < 10 ms (HOCH > 10, KRIT > 20) | |
| Avg DB File Write (ms) | | < 5 ms (HOCH > 5, KRIT > 15) | |
| Avg Redo Write (ms) | | < 2 ms (HOCH > 2, KRIT > 10) | |
| Total Read IOPS | | Kontext | |
| Total Write IOPS | | Kontext | |

### Hot Datafiles (Top 5)

| Datei | Reads | Writes | Avg Read ms | Avg Write ms | Alert |
|-------|-------|--------|-------------|--------------|-------|

### Hot Tablespaces (Top 3)

| Tablespace | Read MB | Write MB | % Total I/O |
|------------|---------|----------|-------------|

### Drill-Down Query (Delta zwischen Snapshots, RAC- & CDB-tauglich, Restart-sicher)

```sql
-- Lizenzhinweis: Erfordert Oracle Diagnostics Pack (CONTROL_MANAGEMENT_PACK_ACCESS >= DIAGNOSTIC).
-- Hinweise:
--   &dbid       : DBID der Ziel-DB (SELECT dbid FROM v$database; bei PDB-lokalem AWR: con_dbid aus v$pdbs)
--   &inst_id    : 0 fuer alle RAC-Instanzen (getrennt ausgewiesen) oder konkrete INSTANCE_NUMBER
--   &snap_begin : Start-Snapshot (Basiszaehler), &snap_end : End-Snapshot
--   readtim/writetim sind in Hundertstelsekunden (centiseconds -> * 10 = ms, TIMED_STATISTICS = TRUE)
WITH raw_stats AS (
  SELECT s.dbid,
         s.instance_number,
         NVL(s.con_id, 0) AS con_id,
         s.snap_id,
         sn.startup_time,
         s.file#,
         s.creation_change#,
         df.filename,
         df.tsname,
         s.phyrds,
         s.phywrts,
         s.readtim,
         s.writetim,
         LAG(sn.startup_time) OVER (
           PARTITION BY s.dbid, s.instance_number, NVL(s.con_id, 0), s.file#, s.creation_change#
           ORDER BY s.snap_id
         ) AS prev_startup_time,
         LAG(s.phyrds) OVER (
           PARTITION BY s.dbid, s.instance_number, NVL(s.con_id, 0), s.file#, s.creation_change#
           ORDER BY s.snap_id
         ) AS prev_phyrds,
         LAG(s.phywrts) OVER (
           PARTITION BY s.dbid, s.instance_number, NVL(s.con_id, 0), s.file#, s.creation_change#
           ORDER BY s.snap_id
         ) AS prev_phywrts,
         LAG(s.readtim) OVER (
           PARTITION BY s.dbid, s.instance_number, NVL(s.con_id, 0), s.file#, s.creation_change#
           ORDER BY s.snap_id
         ) AS prev_readtim,
         LAG(s.writetim) OVER (
           PARTITION BY s.dbid, s.instance_number, NVL(s.con_id, 0), s.file#, s.creation_change#
           ORDER BY s.snap_id
         ) AS prev_writetim
  FROM   dba_hist_filestatxs s
  JOIN   dba_hist_snapshot sn
    ON   sn.dbid            = s.dbid
   AND   sn.instance_number = s.instance_number
   AND   sn.snap_id         = s.snap_id
  JOIN   dba_hist_datafile df
    ON   df.dbid             = s.dbid
   AND   df.file#            = s.file#
   AND   df.creation_change# = s.creation_change#
   AND   NVL(df.con_id, 0)   = NVL(s.con_id, 0)
  WHERE  s.dbid    = &dbid
    AND  s.snap_id BETWEEN &snap_begin AND &snap_end
    AND  (&inst_id = 0 OR s.instance_number = &inst_id)
),
deltas AS (
  SELECT instance_number,
         con_id,
         file#,
         filename,
         tsname,
         CASE
           WHEN prev_startup_time IS NULL THEN NULL
           WHEN startup_time <> prev_startup_time OR phyrds < prev_phyrds THEN phyrds
           ELSE phyrds - prev_phyrds
         END AS d_phyrds,
         CASE
           WHEN prev_startup_time IS NULL THEN NULL
           WHEN startup_time <> prev_startup_time OR phywrts < prev_phywrts THEN phywrts
           ELSE phywrts - prev_phywrts
         END AS d_phywrts,
         CASE
           WHEN prev_startup_time IS NULL THEN NULL
           WHEN startup_time <> prev_startup_time OR readtim < prev_readtim THEN readtim
           ELSE readtim - prev_readtim
         END AS d_readtim,
         CASE
           WHEN prev_startup_time IS NULL THEN NULL
           WHEN startup_time <> prev_startup_time OR writetim < prev_writetim THEN writetim
           ELSE writetim - prev_writetim
         END AS d_writetim,
         CASE
           WHEN prev_startup_time IS NOT NULL AND startup_time <> prev_startup_time THEN 1
           ELSE 0
         END AS restart_flag
  FROM   raw_stats
)
SELECT instance_number,
       con_id,
       tsname,
       filename,
       SUM(d_phyrds)                                              AS phyrds,
       SUM(d_phywrts)                                             AS phywrts,
       ROUND(SUM(d_readtim)  / NULLIF(SUM(d_phyrds),  0) * 10, 2) AS avg_read_ms,
       ROUND(SUM(d_writetim) / NULLIF(SUM(d_phywrts), 0) * 10, 2) AS avg_write_ms,
       MAX(restart_flag)                                          AS had_restart
FROM   deltas
WHERE  d_phyrds IS NOT NULL
GROUP  BY instance_number, con_id, tsname, filename
ORDER  BY SUM(d_phyrds) + SUM(d_phywrts) DESC
FETCH FIRST 10 ROWS ONLY;
```

### FINDINGS_JSON
```json
{
  "agent": "awr-io",
  "severity_max": "KRIT|HOCH|MITTEL|OK",
  "findings": [
    {
      "id": "IO1",
      "metric": "avg_read_ms",
      "value": 0,
      "threshold": 10,
      "severity": "HOCH",
      "hot_file": "",
      "fix_needed": true
    }
  ]
}
```
