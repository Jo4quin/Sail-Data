"""Check that diagnostics never turn historical support into fresh confidence."""

import gzip
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "deployment"))
from audit_wind import audit, digest, summarize, support


def event(t, direction, source="estimated_tack_bisector", **overrides):
    wind = dict(
        source=source,
        ins_wind_from_deg=direction,
        avg_wind_from_deg=direction,
        wind_age_s=0 if source == "estimated_tack_bisector" else 9,
        used_boats=5 if source == "estimated_tack_bisector" else 0,
        tacks=[dict(boats=4, max_deviation_deg=10), dict(boats=1, max_deviation_deg=0)],
    )
    wind.update(overrides)
    return dict(timestamp_ms=t, wind=wind, rows=[])


class WindAuditTests(unittest.TestCase):
    def test_library_audit_preserves_pending_and_rejects_corrupt_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            local = root / "local"
            generation = local / "library/123"
            generation.mkdir(parents=True)
            evidence = root / "evidence.jsonl.gz"
            with gzip.open(evidence, "wt", encoding="utf-8") as stream:
                stream.write(json.dumps(event(1000, 359)) + "\n")
                stream.write(json.dumps(event(6000, 1)) + "\n")
            catalog = dict(
                generation="123",
                races=[
                    dict(
                        id="r",
                        status="analysis_ready",
                        name="Regata 日本",
                        event="Campeonato",
                    ),
                    dict(id="pending", status="gps_ready", reason="Sin geometría"),
                ],
            )
            (local / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
            detail = dict(
                generation="123",
                dataset=str(root / "source"),
                source_sha256={},
                code_sha256={},
                races={
                    "r": dict(
                        evidence_file=str(evidence),
                        evidence_sha256=digest(evidence),
                        sampling_seconds=5,
                        counts={"wind:estimated_tack_bisector": 10},
                    )
                },
            )
            (generation / "report.json").write_text(
                json.dumps(detail), encoding="utf-8"
            )
            with io.TextIOWrapper(io.BytesIO(), encoding="cp1252") as console:
                with redirect_stdout(console):
                    result = audit(local, root / "audit")
            persisted = json.loads(
                (root / "audit/wind-audit.json").read_text(encoding="utf-8")
            )
            self.assertEqual(persisted["races"]["r"]["name"], "Regata 日本")
            self.assertEqual(result["counts"], dict(analyzed_races=1, pending_races=1))
            self.assertEqual(result["pending"][0]["reason"], "Sin geometría")
            self.assertEqual(result["races"]["r"]["evidence_frames"], 2)
            self.assertEqual(
                result["races"]["r"]["sources_at_1s"]["estimated_tack_bisector"], 10
            )
            self.assertEqual(result["confidence_calibration"], "not_validated")
            self.assertTrue((root / "audit/review-cases.csv").exists())
            evidence.write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "Evidencia alterada"):
                audit(local, root / "failed")
            self.assertFalse((root / "failed").exists())

    def test_held_members_are_not_current_support(self):
        held = event(1000, 42, "held_previous")["wind"]
        detail = support(held)
        self.assertEqual(detail["fresh_boats"], 0)
        self.assertIsNone(detail["min_boats_per_tack"])
        self.assertIsNone(detail["max_tack_deviation_deg"])
        fresh = support(event(2000, 42)["wind"])
        self.assertEqual(fresh["min_boats_per_tack"], 1)

    def test_wraparound_missing_and_retained_values(self):
        events = [
            event(0, 359),
            event(5000, 1),
            event(10000, 1, "held_previous"),
            event(15000, None, "unavailable"),
            event(20000, 180),
        ]
        result = summarize(events)
        changes = result["absolute_change_between_display_frames_deg"]
        self.assertEqual(changes["count"], 2)
        self.assertEqual(changes["max"], 2)
        self.assertEqual(result["fresh_support_boats"]["count"], 3)
        self.assertEqual(result["invariant_violations"], {})

    def test_leg_review_is_separate_from_direction_accuracy(self):
        e = event(0, 40)
        e["rows"] = [
            dict(leg_status="assigned", leg_index=0, leg_type="upwind"),
            dict(leg_status="assigned", leg_index=1, leg_type="upwind"),
            dict(leg_status="assigned", leg_index=1, leg_type=None),
        ]
        result = summarize([e], reviewed_types={0: "upwind", 1: "reach"})
        self.assertEqual(
            result["reviewed_leg_types"],
            dict(classified_rows=2, incorrect_rows=1, unclassified_rows=1),
        )
        self.assertNotIn("accuracy", result)

    def test_inconsistent_support_and_time_are_detected(self):
        e = event(0, 30, "held_previous", used_boats=5)
        self.assertEqual(
            summarize([e])["invariant_violations"],
            {"retained_value_with_fresh_support": 1},
        )
        with self.assertRaisesRegex(ValueError, "avanzar"):
            summarize([event(0, 30), event(0, 40)])


if __name__ == "__main__":
    unittest.main()
