"""Check every displayed observation against its silver record and source hash."""

import json
import math
from datetime import datetime
from pathlib import Path

from export_silver import digest, integer, numeric, project, read_csv

root = Path(__file__).resolve().parents[1]
connection = json.loads((root / ".local/connection.json").read_text(encoding="utf-8"))
if connection.get("mode") == "backend-fleet-replay-1":
    from verify_backend import verify

    verify(root / ".local")
    raise SystemExit(0)
session_path = root / ".local/session.json"
assert digest(session_path) == connection["session_sha256"], "Session hash mismatch"
dataset, silver = Path(connection["dataset"]), Path(connection["silver"])
report = json.loads((silver / "report.json").read_text(encoding="utf-8"))
for name, expected in report["source_sha256"].items():
    assert digest(dataset / name) == expected, f"Source changed: {name}"
for name, expected_hash in connection["metadata_sha256"].items():
    assert digest(dataset / name) == expected_hash, f"Metadata changed: {name}"
if connection.get("analytics_code_sha256"):
    assert (
        digest(Path(__file__).with_name("analytics.py"))
        == connection["analytics_code_sha256"]
    )
assert (
    digest(silver / "telemetry.csv.gz") == report["output_sha256"]["telemetry.csv.gz"]
)
session = json.loads(session_path.read_text(encoding="utf-8"))
expected = {}
for race in session["races"]:
    assert race["wind"] is None and race["marks"] == []
    for boat in race["boats"]:
        for point in boat["points"]:
            assert point["silverRecord"] not in expected
            expected[point["silverRecord"]] = race, boat, point
checked = 0
for index, row in enumerate(read_csv(silver / "telemetry.csv.gz"), 2):
    if index not in expected:
        continue
    race, boat, point = expected[index]
    assert (race["id"], boat["id"]) == (row["race_id"], row["competitor_id"])
    assert point["timestampMs"] == integer(row["timestamp_ms"])
    start_ms = round(
        datetime.fromisoformat(race["startUtc"].replace("Z", "+00:00")).timestamp()
        * 1000
    )
    assert point["t"] == (point["timestampMs"] - start_ms) / 1000
    assert point["sourceRecord"] == integer(row["source_record"])
    speed = numeric(row["speed_kmh_clean"])
    if speed is None or speed < 0:
        assert point["speedKnots"] is None
    else:
        assert math.isclose(point["speedKnots"], speed / 1.852, abs_tol=0.000001)
    origin = race["origin"]
    assert (point["x"], point["y"]) == project(
        float(row["latitude_clean"]),
        float(row["longitude_clean"]),
        (origin["latitude"], origin["longitude"]),
    )
    assert point["leg"] == (
        integer(row["leg_index"]) if row["leg_status"] == "assigned" else None
    )
    if point.get("gainM") is not None:
        assert math.isfinite(point["gainM"]) and point["gainPeers"] >= 3
        assert 60 <= point["gainAt"] <= point["t"] <= point["gainAt"] + 5
        assert point["leg"] is not None
    checked += 1
assert checked == len(expected) == connection["counts"]["exported_points"]
print(
    f"Verificadas {checked:,} posiciones contra silver; hashes de bronze y silver sin cambios."
)

control_refs = {}
for race in session["races"]:
    assert all(w["directionValidated"] is False for w in race.get("windEstimates", []))
    for control in race.get("controls", []):
        for point in control["positions"]:
            for record, endpoint, item in zip(
                point["sourceRecords"], point["endpoints"], control["itemIds"]
            ):
                control_refs.setdefault(record, []).append(
                    (race, point, endpoint, item)
                )
control_checked = 0
if control_refs:
    for index, row in enumerate(read_csv(dataset / "control_positions.csv.gz"), 2):
        for race, point, endpoint, item in control_refs.get(index, []):
            assert (row["race_id"], row["positioned_item_id"]) == (race["id"], item)
            origin = race["origin"]
            assert (endpoint["x"], endpoint["y"]) == project(
                float(row["latitude"]),
                float(row["longitude"]),
                (origin["latitude"], origin["longitude"]),
            )
            start_ms = round(
                datetime.fromisoformat(
                    race["startUtc"].replace("Z", "+00:00")
                ).timestamp()
                * 1000
            )
            assert (
                0
                <= point["t"] - (int(row["timestamp_unix_ms"]) - start_ms) / 1000
                <= 30
            )
            control_checked += 1
    assert control_checked == sum(len(refs) for refs in control_refs.values())
    print(
        f"Verificadas {control_checked:,} referencias de posiciones de boyas contra el CSV original."
    )
