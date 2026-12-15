#!/usr/bin/env python3
"""Validate Claude Code skill/agent frontmatter, JSON schemas, and licensing notices.

Uses only the Python standard library (Python 3.9+).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VALID_MODELS = {"inherit", "sonnet", "opus", "haiku"}
ALLOWED_READONLY_AGENT_TOOLS = {"Read", "Grep", "Glob"}
ANALYSIS_AGENTS = {"awr-errors", "awr-waits", "awr-io", "awr-sql", "awr-memory"}
JSON_BLOCK_RE = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)
EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0000FE0F"
    "]"
)


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, Any] | None, str | None]:
    """Parse YAML frontmatter from a Markdown document using stdlib only.

    Returns (data_dict, error_message). If parsing fails or frontmatter is empty,
    data_dict is None and error_message explains why.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "Fehlender YAML-Frontmatter-Start ('---' in Zeile 1)"

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None, "YAML-Frontmatter nicht mit '---' geschlossen"

    fm_lines = lines[1:end_idx]
    data: dict[str, Any] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        if ":" not in raw:
            return None, f"Ungueltige YAML-Zeile im Frontmatter: {raw!r}"

        key, rest = raw.split(":", 1)
        key = key.strip()
        if not key or " " in key:
            return None, f"Ungueltiger YAML-Schluessel: {key!r}"

        val = rest.strip()
        if val in {"|", ">", "|-", ">-"}:
            block_lines: list[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if nxt.startswith((" ", "\t")) or nxt.strip() == "":
                    block_lines.append(nxt.lstrip())
                    i += 1
                else:
                    break
            joiner = "\n" if val.startswith("|") else " "
            data[key] = joiner.join(block_lines).strip()
            continue

        if val == "":
            # Expect block list (- item)
            items: list[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                nxt_stripped = nxt.strip()
                if not nxt_stripped or nxt_stripped.startswith("#"):
                    i += 1
                    continue
                if nxt_stripped.startswith("- "):
                    items.append(_strip_quotes(nxt_stripped[2:].strip()))
                    i += 1
                else:
                    break
            if not items:
                return None, f"Leerer Wert fuer YAML-Schluessel '{key}'"
            data[key] = items
            continue

        if val.startswith("[") and val.endswith("]"):
            try:
                parsed = json.loads(val.replace("'", '"'))
            except json.JSONDecodeError:
                inner = val[1:-1].strip()
                parsed = [_strip_quotes(p) for p in inner.split(",") if p.strip()]
            if not isinstance(parsed, list):
                return None, f"Erwartete Liste fuer '{key}'"
            data[key] = [str(item) for item in parsed]
            i += 1
            continue

        data[key] = _strip_quotes(val)
        i += 1

    if not data:
        return None, "YAML-Frontmatter ist leer (nur Kommentare oder Leerzeilen)"

    return data, None


def validate_skill_file(path: Path) -> list[str]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    fm, err = parse_frontmatter(text)
    if err or fm is None:
        errors.append(f"{path}: {err}")
        return errors

    name = fm.get("name")
    expected_name = path.parent.name
    if not isinstance(name, str) or not KEBAB_RE.match(name):
        errors.append(f"{path}: Pflichtfeld 'name' fehlt oder ist kein kebab-case ({name!r})")
    elif name != expected_name:
        errors.append(f"{path}: 'name' ({name!r}) stimmt nicht mit Ordnername ({expected_name!r}) ueberein")

    desc = fm.get("description")
    if not isinstance(desc, str) or len(desc.strip()) < 20:
        errors.append(f"{path}: Pflichtfeld 'description' fehlt oder ist zu kurz (< 20 Zeichen)")

    if EMOJI_RE.search(text):
        errors.append(f"{path}: Unerlaubte Emojis im Skill-Dokument gefunden")

    return errors


def validate_agent_file(path: Path) -> list[str]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    fm, err = parse_frontmatter(text)
    if err or fm is None:
        errors.append(f"{path}: {err}")
        return errors

    name = fm.get("name")
    expected_name = path.stem
    if not isinstance(name, str) or not KEBAB_RE.match(name):
        errors.append(f"{path}: Pflichtfeld 'name' fehlt oder ist kein kebab-case ({name!r})")
    elif name != expected_name:
        errors.append(f"{path}: 'name' ({name!r}) stimmt nicht mit Dateiname ({expected_name!r}) ueberein")

    desc = fm.get("description")
    if not isinstance(desc, str) or len(desc.strip()) < 20:
        errors.append(f"{path}: Pflichtfeld 'description' fehlt oder ist zu kurz (< 20 Zeichen)")

    model = fm.get("model")
    if not isinstance(model, str) or model not in VALID_MODELS:
        errors.append(f"{path}: Pflichtfeld 'model' ungueltig ({model!r}; erlaubt: {sorted(VALID_MODELS)})")

    tools = fm.get("tools")
    if isinstance(tools, str):
        tools_list = [t.strip() for t in tools.split(",") if t.strip()]
    elif isinstance(tools, list):
        tools_list = [str(t).strip() for t in tools if str(t).strip()]
    else:
        tools_list = []

    if not tools_list:
        errors.append(f"{path}: Pflichtfeld 'tools' fehlt oder ist leer")
    else:
        disallowed = [t for t in tools_list if t not in ALLOWED_READONLY_AGENT_TOOLS]
        if disallowed:
            errors.append(
                f"{path}: Nicht-lesende oder unerwartete Tools fuer Subagent: {disallowed} "
                f"(erlaubt: {sorted(ALLOWED_READONLY_AGENT_TOOLS)})"
            )

    if EMOJI_RE.search(text):
        errors.append(f"{path}: Unerlaubte Emojis im Agent-Dokument gefunden")

    json_blocks = JSON_BLOCK_RE.findall(text)
    if expected_name in ANALYSIS_AGENTS and not json_blocks:
        errors.append(f"{path}: Kein FINDINGS_JSON-Block gefunden")

    for idx, block in enumerate(json_blocks, start=1):
        try:
            payload = json.loads(block)
        except json.JSONDecodeError as exc:
            errors.append(f"{path}: Ungueltiger JSON-Block #{idx}: {exc}")
            continue

        if expected_name in ANALYSIS_AGENTS:
            if payload.get("agent") != expected_name:
                errors.append(
                    f"{path}: FINDINGS_JSON 'agent'={payload.get('agent')!r} erwartet {expected_name!r}"
                )
            if "severity_max" not in payload:
                errors.append(f"{path}: FINDINGS_JSON ohne 'severity_max'")
            findings = payload.get("findings")
            if not isinstance(findings, list) or not findings:
                errors.append(f"{path}: FINDINGS_JSON 'findings' muss eine nicht-leere Beispiel-Liste sein")
            else:
                for f_idx, item in enumerate(findings):
                    if not isinstance(item, dict):
                        errors.append(f"{path}: findings[{f_idx}] ist kein Objekt")
                        continue
                    for req_key in ("id", "severity", "fix_needed"):
                        if req_key not in item:
                            errors.append(f"{path}: findings[{f_idx}] fehlt Pflichtfeld '{req_key}'")
                    if "fix_needed" in item and not isinstance(item["fix_needed"], bool):
                        errors.append(f"{path}: findings[{f_idx}]['fix_needed'] muss boolean sein")

    return errors


def validate_repo(root: Path) -> dict[str, Any]:
    errors: list[str] = []
    checked_skills: list[str] = []
    checked_agents: list[str] = []

    skill_files = sorted(root.glob(".claude/skills/*/SKILL.md"))
    agent_files = sorted(root.glob(".claude/agents/*.md"))

    if not skill_files:
        errors.append("Keine Skills unter .claude/skills/*/SKILL.md gefunden")
    if not agent_files:
        errors.append("Keine Subagenten unter .claude/agents/*.md gefunden")

    for sf in skill_files:
        checked_skills.append(str(sf.relative_to(root)))
        errors.extend(validate_skill_file(sf))

    for af in agent_files:
        checked_agents.append(str(af.relative_to(root)))
        errors.extend(validate_agent_file(af))

    # License notice checks
    diag_required = [
        root / "README.md",
        root / ".claude/skills/awr-analyse/SKILL.md",
        root / ".claude/agents/awr-io.md",
        root / ".claude/agents/awr-sql.md",
    ]
    tuning_required = [
        root / "README.md",
        root / ".claude/skills/awr-analyse/SKILL.md",
        root / ".claude/agents/awr-sql.md",
    ]

    for req_file in diag_required:
        if not req_file.exists():
            errors.append(f"Erwartete Datei fehlt: {req_file.relative_to(root)}")
            continue
        content = req_file.read_text(encoding="utf-8")
        if "Diagnostics Pack" not in content:
            errors.append(f"{req_file.relative_to(root)}: Lizenzhinweis 'Diagnostics Pack' fehlt")
        if "CONTROL_MANAGEMENT_PACK_ACCESS" not in content:
            errors.append(
                f"{req_file.relative_to(root)}: Hinweis auf 'CONTROL_MANAGEMENT_PACK_ACCESS' fehlt"
            )

    for req_file in tuning_required:
        if not req_file.exists():
            continue
        content = req_file.read_text(encoding="utf-8")
        if "Tuning Pack" not in content:
            errors.append(f"{req_file.relative_to(root)}: Lizenzhinweis 'Tuning Pack' fehlt")

    # Check Python scripts for emojis
    for py_file in sorted((root / "scripts").glob("*.py")):
        if EMOJI_RE.search(py_file.read_text(encoding="utf-8")):
            errors.append(f"{py_file.relative_to(root)}: Unerlaubte Emojis im Skript gefunden")

    return {
        "ok": len(errors) == 0,
        "skills_checked": checked_skills,
        "agents_checked": checked_agents,
        "error_count": len(errors),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate oracle-awr-agent-swarm skills, agents, schemas, and license notices."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Repository root directory (default: parent of scripts/)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print validation result as JSON",
    )
    args = parser.parse_args(argv)

    result = validate_repo(args.root.resolve())
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(
            f"Skills geprueft: {len(result['skills_checked'])}, "
            f"Agents geprueft: {len(result['agents_checked'])}"
        )
        if result["ok"]:
            print("OK: Alle Frontmatter-, Schema-, Lizenz- und Hygienepruefungen bestanden.")
        else:
            print(f"FEHLER ({result['error_count']}):")
            for err in result["errors"]:
                print(f"  - {err}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
