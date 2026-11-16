"""Verify every exported metric against saved backend evidence and input hashes."""

import gzip
import json
from datetime import datetime
from pathlib import Path

from export_silver import digest, project


def verify(local):
    local = Path(local)
    report = json.loads((local / "connection.json").read_text(encoding="utf-8"))
    session_path = local / "session.json"
    assert digest(session_path) == report["session_sha256"], "Session hash mismatch"
    dataset = Path(report["dataset"])
    for name, expected in report["source_sha256"].items():
        assert digest(dataset / name) == expected, f"Source changed: {name}"
    assert digest(report["evidence_file"]) == report["evidence_sha256"]
    race = json.loads(session_path.read_text(encoding="utf-8"))["races"][0]
    origin = (race["origin"]["latitude"], race["origin"]["longitude"])
    start_ms = round(
        datetime.fromisoformat(race["startUtc"].replace("Z", "+00:00")).timestamp()
        * 1000
    )
    points = {
        (p["timestampMs"], b["id"]): p for b in race["boats"] for p in b["points"]
    }
    assert len(points) == report["counts"]["exported_points"]
    checked, computed = 0, 0
    mapping = dict(
        legRank="leg_rank",
        rankComparedBoats="rank_compared_boats",
        rankStatus="rank_status",
        rankMethod="rank_method",
        gapToLeaderM="rank_gap_to_leader_m",
        legType="leg_type",
        speedKnots="gps_speed_knots",
        courseDeg="gps_course_deg",
        sourceRecord="source_record",
        syncSourceRecords="sync_source_records",
    )
    wind_frames = {w["t"]: w for w in race["backendWind"]}
    with gzip.open(report["evidence_file"], "rt", encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            timestamp = event["timestamp_ms"]
            w = wind_frames[(timestamp - start_ms) / 1000]
            assert w["fromDeg"] == event["wind"]["ins_wind_from_deg"]
            assert w["avgFromDeg"] == event["wind"]["avg_wind_from_deg"]
            assert w["source"] == event["wind"]["source"]
            labels = {r["competitor_id"]: r for r in event["gains"]}
            for row in event["rows"]:
                point = points.get((timestamp, row["competitor_id"]))
                if point is None:
                    continue
                assert point["t"] == (timestamp - start_ms) / 1000
                assert (point["x"], point["y"]) == project(
                    row["latitude_clean"], row["longitude_clean"], origin
                )
                for field, backend_field in mapping.items():
                    assert point[field] == row.get(backend_field), (field, timestamp)
                label = labels.get(row["competitor_id"])
                for field, backend_field in dict(
                    gainM="relative_gain_m",
                    positionsGained="positions_gained_in_cohort",
                ).items():
                    assert point[field] == (label[backend_field] if label else None)
                if point["gainM"] is not None:
                    assert point["gainStatus"] == "computed"
                    assert point["gainEndMs"] == timestamp
                    assert timestamp - point["gainStartMs"] == 30000
                    computed += 1
                checked += 1
    assert checked == len(points)
    assert computed == report["counts"].get("gain:computed", 0)
    print(
        f"Verificados {checked} puntos y {computed} ganancias contra el backend; fuente y evidencia intactas."
    )


if __name__ == "__main__":
    verify(Path(__file__).resolve().parents[1] / ".local")
