import csv
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from export_silver import digest, export_session


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dataset = self.root / "bronze"
        self.silver = self.root / "silver"
        self.dataset.mkdir()
        self.silver.mkdir()
        self.output = self.root / "session.json"
        self.write_csv(
            self.dataset / "races.csv",
            [
                dict(
                    race_id="r",
                    race_name="Regata real de prueba",
                    event_name="Evento",
                    race_start_utc="2026-08-16T12:00:00Z",
                )
            ],
        )
        self.write_csv(
            self.dataset / "boats.csv",
            [
                dict(
                    race_id="r",
                    competitor_id=b,
                    competitor_entry=b,
                    boat_short_name=b,
                    class_id="c",
                )
                for b in ["a", "b"]
            ],
        )
        self.write_csv(
            self.dataset / "classes.csv",
            [dict(race_id="r", class_id="c", class_name="Optimist")],
        )
        (self.dataset / "manifest.json").write_text("{}")
        self.base = 1786881600000

    def write_csv(self, path, rows):
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def row(self, seconds, **overrides):
        return dict(
            dict(
                race_id="r",
                competitor_id="a",
                timestamp_ms=self.base + seconds * 1000,
                latitude_clean=35,
                longitude_clean=-3 + seconds / 10000,
                latitude=80,
                longitude=100,
                speed_kmh_clean="18.52",
                speed_kmh="999",
                gps_course_deg="90",
                leg_index="0",
                leg_status="assigned",
                gps_position_quality="observed",
                speed_quality="observed",
                segment_id=0,
                source_record=100 + seconds,
            ),
            **overrides,
        )

    def prepare(self, rows):
        self.write_csv(self.silver / "telemetry.csv.gz", rows)
        report = dict(
            schema_version="silver-partial-2-gps",
            processing_mode="retrospective",
            output_sha256={
                "telemetry.csv.gz": digest(self.silver / "telemetry.csv.gz")
            },
            source_sha256={
                name: digest(self.dataset / name)
                for name in ["races.csv", "manifest.json"]
            },
        )
        report["source_sha256"]["telemetry.csv.gz"] = "bronze-test-hash"
        (self.silver / "report.json").write_text(json.dumps(report))

    def export(self):
        export_session(
            self.dataset, self.silver, self.output, backend_commit="test-commit"
        )
        return json.loads(self.output.read_text())["races"][0]

    def test_units_shared_clock_nulls_and_source_references(self):
        self.prepare(
            [
                self.row(0),
                self.row(5, speed_kmh_clean="0"),
                self.row(
                    10,
                    speed_kmh_clean="",
                    gps_course_deg="",
                    leg_status="missing_next_passing",
                ),
                self.row(5, competitor_id="b"),
            ]
        )
        before = {
            p: digest(p) for p in [*self.dataset.iterdir(), *self.silver.iterdir()]
        }
        race = self.export()
        a, b = race["boats"]
        self.assertEqual([p["speedKnots"] for p in a["points"]], [10, 0, None])
        self.assertIsNone(a["points"][2]["courseDeg"])
        self.assertIsNone(a["points"][2]["leg"])
        self.assertEqual(b["points"][0]["t"], 5)
        self.assertEqual(a["points"][0]["sourceRecord"], 100)
        self.assertEqual(a["points"][0]["silverRecord"], 2)
        self.assertEqual(a["points"][0]["timestampMs"], self.base)
        self.assertEqual(a["points"][0]["x"], 0)
        self.assertGreater(a["points"][1]["x"], 0)
        self.assertIsNone(race["wind"])
        self.assertEqual(race["marks"], [])
        self.assertTrue(all(p.get("gainM") is None for p in a["points"]))
        self.assertEqual(before, {p: digest(p) for p in before})

    def test_sampling_preserves_leg_and_segment_changes_and_missing_coordinates(self):
        self.prepare(
            [
                self.row(0),
                self.row(1),
                self.row(2, leg_index=1),
                self.row(3, leg_index=1, segment_id=1),
                self.row(4, latitude_clean=""),
                self.row(5, segment_id=1),
                self.row(20, segment_id=1),
            ]
        )
        points = self.export()["boats"][0]["points"]
        self.assertEqual([p["t"] for p in points], [0, 2, 3, 5, 20])
        self.assertEqual(
            [p["breakBefore"] for p in points], [False, False, True, True, True]
        )

    def test_corrupt_silver_does_not_replace_existing_session(self):
        self.prepare([self.row(0)])
        self.output.write_text("previous valid session")
        with (self.silver / "telemetry.csv.gz").open("ab") as stream:
            stream.write(b"corruption")
        with self.assertRaisesRegex(ValueError, "hash"):
            self.export()
        self.assertEqual(self.output.read_text(), "previous valid session")

    def test_wrong_metadata_and_duplicate_times_are_rejected(self):
        self.prepare([self.row(0), self.row(0)])
        with self.assertRaisesRegex(ValueError, "duplicada"):
            self.export()
        (self.dataset / "manifest.json").write_text('{"different":true}')
        with self.assertRaisesRegex(ValueError, "fuente"):
            self.export()


if __name__ == "__main__":
    unittest.main()
