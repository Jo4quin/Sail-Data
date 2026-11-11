"""Exercise per-race reference selection and real preparation-to-analysis publication."""

import csv
import gzip
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyze_library as analysis
from connect_library import build_library
from verify_library_analysis import verify_race


class AnalysisTests(unittest.TestCase):
    def test_confirmation_is_required_and_per_race_override_wins(self):
        with self.assertRaises(ValueError):
            analysis.reference_for({}, "r")
        with self.assertRaises(ValueError):
            analysis.reference_for(
                {"default": {"leg_index": True, "confirmation": "yes"}}, "r"
            )
        config = {
            "default": {"leg_index": 0, "confirmation": "all first upwind"},
            "races": {"r": {"leg_index": 2, "confirmation": "reviewed exception"}},
        }
        self.assertEqual(analysis.reference_for(config, "r")["leg_index"], 2)
        self.assertEqual(analysis.reference_for(config, "other")["leg_index"], 0)

    def test_real_pipeline_publishes_one_race_without_changing_source_or_prior_generation(
        self,
    ):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            source.mkdir()
            local = root / "local"
            base = 1786881600000
            tables = {
                "races.csv": [
                    dict(
                        race_id="r",
                        event_id="e",
                        route_id="route",
                        race_name="Race",
                        event_name="Event",
                        race_start_utc="2026-08-16T12:00:00Z",
                    )
                ],
                "boats.csv": [dict(race_id="r", competitor_id="a", class_id="c")],
                "classes.csv": [dict(race_id="r", class_id="c", class_name="Optimist")],
                "routes.csv": [
                    dict(
                        race_id="r",
                        route_id="route",
                        sequence=i,
                        control_id=c,
                        positioned_item_ids=c,
                        control_short_name=c,
                    )
                    for i, c in enumerate(["start", "finish"])
                ],
                "control_passings.csv": [
                    dict(
                        race_id="r",
                        competitor_id="a",
                        sequence=i,
                        control_id=c,
                        timestamp_unix_ms=base + i * 40000,
                    )
                    for i, c in enumerate(["start", "finish"])
                ],
                "control_positions.csv.gz": [
                    dict(
                        race_id="r",
                        positioned_item_id=c,
                        timestamp_unix_ms=base + t * 1000,
                        latitude=i * 0.001,
                        longitude=0,
                    )
                    for i, c in enumerate(["start", "finish"])
                    for t in range(0, 41, 5)
                ],
                "telemetry.csv.gz": [
                    dict(
                        race_id="r",
                        competitor_id="a",
                        timestamp_unix_ms=base + t * 1000,
                        latitude=t * 0.00001,
                        longitude=0,
                        speed_kmh=4,
                    )
                    for t in range(0, 41, 5)
                ],
            }
            for name, rows in tables.items():
                opener = gzip.open if name.endswith(".gz") else open
                with opener(source / name, "wt", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
            (source / "manifest.json").write_text("{}")
            before = {p.name: analysis.digest(p) for p in source.iterdir()}
            initial, _ = build_library(source, local)
            old = local / "library" / initial["generation"] / "r.json"
            old_bytes = old.read_bytes()
            config = root / "references.json"
            config.write_text(
                json.dumps(
                    {"default": {"leg_index": 0, "confirmation": "test fixture"}}
                )
            )
            with patch.object(analysis, "ProcessPoolExecutor", ThreadPoolExecutor):
                report = analysis.analyze_library(local, config, workers=1)
            self.assertEqual(report["analysis_errors"], {})
            checked = verify_race(
                local / "library" / report["generation"] / "r.json",
                report["races"]["r"],
            )
            self.assertEqual(checked["points"], report["races"]["r"]["points"])
            self.assertEqual(report["counts"]["analysis_ready"], 1)
            self.assertEqual(report["counts"]["gps_ready"], 0)
            self.assertEqual(old.read_bytes(), old_bytes)
            current = json.loads(
                (local / "library" / report["generation"] / "r.json").read_text()
            )["races"][0]
            self.assertEqual(current["analysis"]["reference"]["leg_index"], 0)
            self.assertTrue(
                any(w["fromDeg"] is not None for w in current["backendWind"])
            )
            self.assertTrue(
                all(p["gainM"] is None for b in current["boats"] for p in b["points"])
            )
            self.assertEqual(
                before, {p.name: analysis.digest(p) for p in source.iterdir()}
            )
            # A rerun uses completed evidence rather than recalculating; unknown IDs cannot publish.
            with (
                patch.object(analysis, "ProcessPoolExecutor", ThreadPoolExecutor),
                patch.object(
                    analysis,
                    "prepare_analysis",
                    side_effect=AssertionError("must reuse"),
                ),
            ):
                reused = analysis.analyze_library(local, config, workers=1)
            self.assertEqual(reused["analysis_errors"], {})
            pointer = (local / "catalog.json").read_bytes()
            with self.assertRaises(ValueError):
                analysis.analyze_library(local, config, only=["missing"])
            self.assertEqual((local / "catalog.json").read_bytes(), pointer)
