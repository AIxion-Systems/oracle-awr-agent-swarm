---
# AWR Subagent: fix
# Author  : Christoph Bauermeister | AIxion Systems | https://aixion.eu
# Email   : christoph.bauermeister@aixion.eu
# Sources : JAS-MIN (ora600pl/jas-min), Oracle TGDBA Docs
---

# Subagent: Remediation Guide
# Input: Aggregierter FINDINGS_JSON aller Subagents
# Nur für Findings mit fix_needed: true
# Max Output: 800 Token

$ARGUMENTS

Für jedes Finding mit fix_needed=true eine kompakte Anleitung.
Sortierung: KRIT → HOCH → MITTEL. Kein Fliesstext.

---
### [ID] [PROBLEM] — [SCHWERE]
**Wartungsfenster**: JA ⚠️ / NEIN ✅  |  **Risiko**: NIEDRIG/MITTEL/HOCH

**Ursache** (1 Satz):

```sql
-- Schritt 1: Sichern
SELECT name, value FROM V$PARAMETER WHERE name = 'param';

-- Schritt 2: Aktion
ALTER SYSTEM SET param = wert SCOPE=BOTH;

-- Schritt 3: Verifikation
SELECT name, value FROM V$PARAMETER WHERE name = 'param';
-- Soll: [konkreter Wert]

-- Rollback
ALTER SYSTEM SET param = ORIGINAL_WERT SCOPE=BOTH;
```

**Ergebnis:** [Metric] von [IST] auf [SOLL]
**AWR-Check nach:** [X]h — prüfe: [Metric1], [Metric2]

---
[Wiederholen für jedes Finding]
