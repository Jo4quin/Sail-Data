"""Exercise the committed pipeline through the same entry point as npm run connect."""

import csv
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import connect_data
from export_silver import digest


class PipelineConnectionTests(unittest.TestCase):
    def test_current_pipeline_and_reused_silver_produce_a_traceable_session(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataset, frontend = root / "bronze", root / "frontend"
            dataset.mkdir()
            base = 1786881600000
            tables = {
                "races.csv": [
                    dict(
                        race_id="r",
                        route_id="route",
                        race_name="Regata de integración",
                        event_name="Prueba",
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
                        control_id=control,
                        positioned_item_ids=control,
                        control_short_name=control,
                        control_name=control,
                    )
                    for i, control in enumerate(("start", "finish"))
                ],
                "control_passings.csv": [
                    dict(
                        race_id="r",
                        competitor_id="a",
                        sequence=i,
                        control_id=control,
                        timestamp_unix_ms=base + i * 10000,
                    )
                    for i, control in enumerate(("start", "finish"))
                ],
                "control_positions.csv.gz": [
                    dict(
                        race_id="r",
                        positioned_item_id=control,
                        timestamp_unix_ms=base,
                        latitude=0,
                        longitude=i * 0.001,
                    )
                    for i, control in enumerate(("start", "finish"))
                ],
                "telemetry.csv.gz": [
                    dict(
                        race_id="r",
                        competitor_id="a",
                        timestamp_unix_ms=base + t * 1000,
                        latitude=0,
                        longitude=t * 0.00001,
                        speed_kmh=3.6,
                    )
                    for t in (0, 5, 10)
                ],
            }
            for name, rows in tables.items():
                opener = gzip.open if name.endswith(".gz") else open
                with opener(dataset / name, "wt", encoding="utf-8", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
            (dataset / "manifest.json").write_text("{}")
            before = {p.name: digest(p) for p in dataset.iterdir()}
            argv = ["connect_data.py", "--dataset", str(dataset), "--max-races", "1"]
            with patch.object(connect_data, "FRONTEND", frontend):
                with patch.object(sys, "argv", argv):
                    connect_data.main()
                connection = json.loads(
                    (frontend / ".local/connection.json").read_text()
                )
                session = json.loads((frontend / ".local/session.json").read_text())
                race = session["races"][0]
                self.assertEqual(
                    race["source"]["schema"], "silver-partial-6-estimated-marks"
                )
                self.assertEqual(connection["races"], 1)
                self.assertEqual(connection["boats"], 1)
                self.assertEqual(connection["counts"]["exported_points"], 3)
                self.assertEqual(
                    race["source"]["backendCommit"],
                    connect_data.git("rev-parse", "HEAD").decode().strip(),
                )
                self.assertEqual(race["analysis"]["version"], "gps-descriptive-1")
                with patch.object(
                    sys, "argv", [*argv, "--silver", connection["silver"]]
                ):
                    connect_data.main()
                reused = json.loads((frontend / ".local/connection.json").read_text())
                self.assertEqual(reused["session_sha256"], connection["session_sha256"])
            self.assertEqual(before, {p.name: digest(p) for p in dataset.iterdir()})


if __name__ == "__main__":
    unittest.main()
