---
# AWR Subagent: sql
# Author  : Christoph Bauermeister | AIxion Systems | https://aixion.eu
# Email   : christoph.bauermeister@aixion.eu
# Sources : JAS-MIN (ora600pl/jas-min), Oracle TGDBA Docs
---

# Subagent: SQL Ressourcen-Analyse
# Input: FINDINGS_CONTEXT + SQL Statistics Section
# Max Output: 600 Token

$ARGUMENTS

### Top SQL nach Elapsed Time (Top 5)

| SQL_ID | Elapsed s | Avg Exec ms | Execs | CPU s | Reads | Problem |
|--------|-----------|-------------|-------|-------|-------|---------|

### Top SQL nach Buffer Gets (Top 3)

| SQL_ID | Buffer Gets | Avg/Exec | Rows/Exec | Problem |
|--------|-------------|----------|-----------|---------|

### Top SQL nach Disk Reads (Top 3)

| SQL_ID | Phys Reads | Avg/Exec | Problem |
|--------|------------|----------|---------|

Flag-Regeln:
- Avg Exec > 10s → KRIT
- Buffer Gets/Exec > 100.000 → HOCH (Full Scan / Index-Problem)
- Disk Reads/Exec > 10.000 → HOCH
- Hard Parses > 100/min → MITTEL

### SQL Tuning Advisor
```sql
-- Source: DBMS_SQLTUNE (Oracle Built-in, Oracle Docs)
DECLARE l VARCHAR2(30);
BEGIN
  l := DBMS_SQLTUNE.CREATE_TUNING_TASK(
         sql_id=>'&SQL_ID', time_limit=>300, task_name=>'TUNE_&SQL_ID');
  DBMS_SQLTUNE.EXECUTE_TUNING_TASK(l);
  DBMS_OUTPUT.PUT_LINE(DBMS_SQLTUNE.REPORT_TUNING_TASK(l));
END;
/
```

### FINDINGS_JSON
```json
{
  "agent": "awr-sql",
  "severity_max": "KRIT|HOCH|MITTEL|OK",
  "findings": [
    {"id": "S1", "sql_id": "", "metric": "elapsed_avg_ms", "value": 0, "severity": "HOCH", "fix_needed": true}
  ]
}
```
