"""Unit tests for scripts/extract_awr.py (stdlib unittest only)."""

from __future__ import annotations

import unittest
from pathlib import Path

from scripts import extract_awr as ea

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = REPO_ROOT / "examples"


class TestExtractAwr(unittest.TestCase):
    def test_extract_day1_baseline_is_ok(self) -> None:
        rep = ea.extract_awr_html(EXAMPLES / "awr_day1.html")
        self.assertEqual(rep["metadata"]["db_name"], "DEMODB")
        self.assertEqual(rep["metadata"]["release"], "19.24.0.0.0")
        self.assertEqual(rep["metadata"]["rac"], "YES")
        self.assertEqual(rep["metadata"]["snap_begin"], 1001)
        self.assertEqual(rep["metadata"]["snap_end"], 1002)
        self.assertEqual(rep["triage"]["awr-errors"], "NICHT_GEPRUEFT")
        self.assertEqual(rep["triage"]["awr-io"], "OK")
        self.assertEqual(rep["triage"]["awr-sql"], "OK")
        self.assertEqual(rep["triage"]["awr-memory"], "OK")

    def test_extract_day3_incident_triggers_triage(self) -> None:
        rep = ea.extract_awr_html(EXAMPLES / "awr_day3.html")
        self.assertEqual(rep["triage"]["awr-waits"], "KRIT")
        self.assertEqual(rep["triage"]["awr-io"], "KRIT")
        self.assertEqual(rep["triage"]["awr-sql"], "KRIT")
        self.assertEqual(rep["triage"]["awr-memory"], "HOCH")
        self.assertGreater(rep["sga_best_gain_pct"], 5.0)
        self.assertTrue(all(s["sql_id_valid"] for s in rep["sql_elapsed"]))

    def test_parse_alert_log(self) -> None:
        al = ea.parse_alert_log(EXAMPLES / "alert_sample.log")
        self.assertTrue(al["alert_log_provided"])
        self.assertEqual(al["severity_max"], "HOCH")
        codes = {e["code"]: e["count"] for e in al["ora_errors"]}
        self.assertEqual(codes["ORA-01555"], 2)
        self.assertEqual(codes["ORA-00060"], 1)
        self.assertEqual(codes["ORA-01652"], 2)

    def test_two_sided_mad_detects_up_and_down_anomalies(self) -> None:
        reports = [
            ea.extract_awr_html(EXAMPLES / "awr_day1.html"),
            ea.extract_awr_html(EXAMPLES / "awr_day2.html"),
            ea.extract_awr_html(EXAMPLES / "awr_day3.html"),
        ]
        trend = ea.compute_trend(reports)
        self.assertEqual(trend["sample_size"], 3)
        self.assertTrue(trend["small_sample_warning"])
        by_metric = {a["metric"]: a for a in trend["anomalies"]}
        self.assertIn("db_time_s", by_metric)
        self.assertEqual(by_metric["db_time_s"]["direction"], "UP")
        self.assertIn("buffer_cache_hit_pct", by_metric)
        self.assertEqual(by_metric["buffer_cache_hit_pct"]["direction"], "DOWN")
        self.assertIn("log_file_sync_ms", by_metric)
        self.assertEqual(by_metric["log_file_sync_ms"]["direction"], "UP")

    def test_mad_zero_fallback_detects_drop_from_constant_baseline(self) -> None:
        res = ea.detect_mad_anomalies(
            [99.1, 99.1, 99.1, 88.0],
            ["d1", "d2", "d3", "d4"],
            is_percent=True,
        )
        self.assertEqual(res["mad"], 0.0)
        self.assertEqual(len(res["anomalies"]), 1)
        self.assertEqual(res["anomalies"][0]["report"], "d4")
        self.assertEqual(res["anomalies"][0]["direction"], "DOWN")
        self.assertEqual(res["anomalies"][0]["method"], "MAD_ZERO_FALLBACK")


if __name__ == "__main__":
    unittest.main()
