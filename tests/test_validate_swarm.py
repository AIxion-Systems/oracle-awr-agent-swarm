"""Unit tests for scripts/validate_swarm.py (stdlib unittest only)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts import validate_swarm as vs

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestValidateSwarm(unittest.TestCase):
    def test_parse_frontmatter_rejects_comment_only(self) -> None:
        doc = "---\n# just a comment\n# another comment\n---\n# Body\n"
        fm, err = vs.parse_frontmatter(doc)
        self.assertIsNone(fm)
        self.assertIsNotNone(err)
        self.assertIn("leer", err)

    def test_parse_frontmatter_valid_with_inline_list(self) -> None:
        doc = (
            "---\n"
            "name: awr-io\n"
            "description: Analysiert Storage und I/O Latenzen aus Oracle AWR Reports.\n"
            "model: inherit\n"
            'tools: ["Read", "Grep", "Glob"]\n'
            "---\n# Body\n"
        )
        fm, err = vs.parse_frontmatter(doc)
        self.assertIsNone(err)
        self.assertIsNotNone(fm)
        assert fm is not None
        self.assertEqual(fm["name"], "awr-io")
        self.assertEqual(fm["model"], "inherit")
        self.assertEqual(fm["tools"], ["Read", "Grep", "Glob"])

    def test_agent_missing_fix_needed_is_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "awr-io.md"
            p.write_text(
                "---\n"
                "name: awr-io\n"
                "description: Valid description with more than twenty characters.\n"
                "model: inherit\n"
                'tools: ["Read"]\n'
                "---\n"
                "```json\n"
                '{"agent": "awr-io", "severity_max": "HOCH", "findings": [{"id": "IO1", "severity": "HOCH"}]}\n'
                "```\n",
                encoding="utf-8",
            )
            errs = vs.validate_agent_file(p)
            self.assertTrue(any("fix_needed" in e for e in errs), errs)

    def test_agent_disallowed_tool_is_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "awr-fix.md"
            p.write_text(
                "---\n"
                "name: awr-fix\n"
                "description: Valid description with more than twenty characters.\n"
                "model: inherit\n"
                'tools: ["Read", "Bash"]\n'
                "---\n# Body\n",
                encoding="utf-8",
            )
            errs = vs.validate_agent_file(p)
            self.assertTrue(any("Bash" in e for e in errs), errs)

    def test_emoji_is_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "awr-fix.md"
            p.write_text(
                "---\n"
                "name: awr-fix\n"
                "description: Valid description with more than twenty characters.\n"
                "model: inherit\n"
                'tools: ["Read"]\n'
                "---\nWartungsfenster: JA \u26a0\ufe0f\n",
                encoding="utf-8",
            )
            errs = vs.validate_agent_file(p)
            self.assertTrue(any("Emoji" in e for e in errs), errs)

    def test_repo_passes_validation(self) -> None:
        res = vs.validate_repo(REPO_ROOT)
        self.assertTrue(res["ok"], f"Validation failed: {res['errors']}")
        self.assertEqual(len(res["skills_checked"]), 1)
        self.assertEqual(len(res["agents_checked"]), 7)


if __name__ == "__main__":
    unittest.main()
