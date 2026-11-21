"""Catalog preparation must preserve evidence and avoid invented tactical metrics."""

import csv
import gzip
import json
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import connect_library as library


def prepared(t=0, **changes):
    return dict(
        competitor_id="a",
        timestamp_ms=1786881600000 + t * 1000,
        latitude_clean=35.29,
        longitude_clean=-2.93,
        leg_index=0,
        leg_status="assigned",
        segment_id=0,
        gps_speed_knots=0,
        gps_course_deg=359,
        gps_position_quality="original",
        source_record=200 + t,
        **changes,
    )


class LibraryTests(unittest.TestCase):
    def test_sampling_preserves_leg_changes_gaps_zero_and_source_records(self):
        rows = [
            prepared(0),
            prepared(1),
            prepared(2),
            prepared(3),
            prepared(4),
            prepared(5),
            prepared(20),
        ]
        rows[2]["leg_index"] = 1
        rows[3]["latitude_clean"] = None
        rows[4]["leg_index"] = 1
        original = deepcopy(rows)
        session = library.gps_session(
            rows,
            dict(
                race_id="r",
                event_id="e",
                event_name="Evento",
                race_name="Race",
                race_start_utc="2026-08-16T12:00:00Z",
            ),
            [dict(competitor_id="a")],
            [],
            {"telemetry.csv.gz": "hash"},
            99,
        )
        race = session["races"][0]
        points = race["boats"][0]["points"]
        self.assertEqual([p["t"] for p in points], [0, 2, 4, 5, 20])
        self.assertEqual(points[0]["speedKnots"], 0)
        self.assertEqual(points[2]["sourceRecord"], 204)
        self.assertTrue(points[2]["breakBefore"])
        self.assertTrue(points[-1]["breakBefore"])
        self.assertTrue(all("gainM" not in p and "legRank" not in p for p in points))
        self.assertIsNone(race["wind"])
        self.assertEqual(rows, original)

    def test_catalog_exclusion_missing_data_and_atomic_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataset = root / "dataset"
            dataset.mkdir()
            local = root / "local"
            ids = ["active", library.EXCLUDED_RACE, "missing"]
            tables = {
                "races.csv": [
                    dict(
                        race_id=id,
                        event_id="event"
                        if id != library.EXCLUDED_RACE
                        else "excluded-event",
                        event_name="Campeonato náutico 日本",
                        race_name=id,
                        race_start_utc="2026-08-16T12:00:00Z",
                        route_id="route",
                    )
                    for id in ids
                ],
                "boats.csv": [dict(race_id=id, competitor_id="a") for id in ids],
                "classes.csv": [dict(race_id=id, class_name="Optimist") for id in ids],
                "routes.csv": [
                    dict(race_id=id, route_id="route", sequence=i, control_id=str(i))
                    for id in ids
                    for i in range(2)
                ],
                "control_passings.csv": [
                    dict(
                        race_id=id,
                        competitor_id="a",
                        sequence=i,
                        control_id=str(i),
                        timestamp_unix_ms=1786881600000 + i * 10000,
                    )
                    for id in ids
                    for i in range(2)
                ],
                "control_positions.csv.gz": [dict(race_id=id) for id in ids],
                "telemetry.csv.gz": [dict(race_id=id) for id in ids[:2]],
            }
            for name, rows in tables.items():
                opener = gzip.open if name.endswith(".gz") else open
                with opener(
                    dataset / name, "wt", encoding="utf-8", newline=""
                ) as stream:
                    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
            (dataset / "manifest.json").write_text("{}", encoding="utf-8")
            with (
                patch.object(
                    library, "_read_control_blocks", return_value=(row for row in [])
                ),
                patch.object(
                    library, "process_race", return_value=([prepared()], [], {})
                ) as process,
            ):
                catalog, report = library.build_library(dataset, local)
            self.assertEqual(process.call_count, 1)
            self.assertEqual(process.call_args.args[0][0]["source_record"], 2)
            self.assertEqual(catalog["sourceRaceCount"], 3)
            self.assertEqual(catalog["activeRaceCount"], 2)
            self.assertEqual(catalog["eventCount"], 1)
            self.assertNotIn(library.EXCLUDED_RACE, [r["id"] for r in catalog["races"]])
            self.assertEqual(report["counts"]["excluded_race_rows"], 1)
            self.assertEqual(
                {r["status"] for r in catalog["races"]}, {"gps_ready", "unavailable"}
            )
            for path in [local / "catalog.json", *(local / "library").rglob("*.json")]:
                parsed = json.loads(path.read_text(encoding="utf-8"))
                self.assertNotIn("\ufffd", str(parsed))
            self.assertEqual(
                json.loads((local / "catalog.json").read_bytes())["races"][0]["event"],
                "Campeonato náutico 日本",
            )
            before = (local / "catalog.json").read_bytes()
            # A systemic failure must not replace the previously usable library.
            with (
                patch.object(
                    library, "_read_control_blocks", return_value=(row for row in [])
                ),
                patch.object(
                    library, "process_race", side_effect=RuntimeError("interrupted")
                ),
            ):
                with self.assertRaisesRegex(RuntimeError, "interrupted"):
                    library.build_library(dataset, local)
            self.assertEqual((local / "catalog.json").read_bytes(), before)
            self.assertEqual(json.loads(before)["generation"], catalog["generation"])

    def test_catalog_uses_utf8_with_cp1252_default(self):
        with patch(
            "io.text_encoding",
            side_effect=lambda encoding, stacklevel=2: (
                "cp1252" if encoding in (None, "locale") else encoding
            ),
        ):
            self.test_catalog_exclusion_missing_data_and_atomic_publication()


if __name__ == "__main__":
    unittest.main()
