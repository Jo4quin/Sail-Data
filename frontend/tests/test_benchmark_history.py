"""Check measurement scope and failed-run evidence without a historical dataset."""

import json
import platform
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "deployment"))
import benchmark_history as bench
from test_library_analysis import analysis_fixture


class BenchmarkTests(unittest.TestCase):
    def test_rss_includes_descendants_but_not_siblings(self):
        rows = "1 0 100\n2 1 200\n3 2 300\n4 1 400\n5 3 500\n"
        self.assertEqual(bench.tree_rss(rows, 2), 1000 * 1024)
        self.assertEqual(bench.tree_rss(rows, 99), 0)

    @unittest.skipUnless(platform.system() in {"Darwin", "Linux"}, "ps measurement")
    def test_failed_stage_keeps_report_and_never_reuses_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, _, _ = analysis_fixture(Path(tmp))
            output = Path(tmp) / "benchmark"
            failed = dict(
                returncode=7,
                seconds=0.01,
                log="gps_and_legs.log",
                observed_peak_tree_rss_bytes=100,
            )
            with (
                patch.object(bench, "sample_rss", return_value=100),
                patch.object(bench, "measured_stage", return_value=failed) as measured,
            ):
                with self.assertRaisesRegex(RuntimeError, "gps_and_legs"):
                    bench.benchmark(source, output)
                self.assertEqual(measured.call_count, 1)
            report = json.loads((output / "benchmark-report.json").read_bytes())
            self.assertEqual(report["status"], "failed")
            self.assertEqual(report["stages"]["gps_and_legs"]["returncode"], 7)
            before = (output / "benchmark-report.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "salida nueva"):
                bench.benchmark(source, output)
            self.assertEqual((output / "benchmark-report.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
