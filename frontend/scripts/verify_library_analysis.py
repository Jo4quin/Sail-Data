"""Compare every displayed fleet metric and wind frame with saved backend evidence."""

import argparse
import gzip
import json
from datetime import datetime
from pathlib import Path

from export_silver import digest, project


def verify_race(session_file, report):
    assert digest(session_file) == report["session_sha256"], "Session hash mismatch"
    assert digest(report["evidence_file"]) == report["evidence_sha256"], (
        "Evidence hash mismatch"
    )
    race = json.loads(Path(session_file).read_text(encoding="utf-8"))["races"][0]
    origin = (race["origin"]["latitude"], race["origin"]["longitude"])
    start = round(
        datetime.fromisoformat(race["startUtc"].replace("Z", "+00:00")).timestamp()
        * 1000
    )
    points = {
        (p["timestampMs"], b["id"]): p for b in race["boats"] for p in b["points"]
    }
    winds = {w["t"]: w for w in race["backendWind"]}
    checked = set()
    wind_checked = set()
    computed = 0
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
    with gzip.open(report["evidence_file"], "rt", encoding="utf-8") as stream:
        for line in stream:
            event = json.loads(line)
            timestamp = event["timestamp_ms"]
            elapsed = (timestamp - start) / 1000
            w = winds[elapsed]
            wind_checked.add(elapsed)
            for frontend, backend in [
                ("fromDeg", "ins_wind_from_deg"),
                ("avgFromDeg", "avg_wind_from_deg"),
                ("source", "source"),
                ("boatCount", "used_boats"),
                ("ageS", "wind_age_s"),
            ]:
                assert w[frontend] == event["wind"][backend], (
                    race["id"],
                    elapsed,
                    frontend,
                )
            labels = {r["competitor_id"]: r for r in event["gains"]}
            for row in event["rows"]:
                key = (timestamp, row["competitor_id"])
                point = points.get(key)
                if point is None:
                    continue
                assert key not in checked
                checked.add(key)
                assert point["t"] == elapsed
                assert (point["x"], point["y"]) == project(
                    row["latitude_clean"], row["longitude_clean"], origin
                )
                for field, backend in mapping.items():
                    assert point[field] == row.get(backend), (race["id"], key, field)
                label = labels.get(row["competitor_id"])
                for field, backend in [
                    ("gainM", "relative_gain_m"),
                    ("positionsGained", "positions_gained_in_cohort"),
                ]:
                    assert point[field] == (label[backend] if label else None), (
                        race["id"],
                        key,
                        field,
                    )
                assert point["gainPeers"] == (
                    len(label["relative_gain_neighbor_ids"]) if label else None
                )
                assert point["gainStartMs"] == (
                    label["relative_gain_start_ms"] if label else None
                )
                assert point["gainEndMs"] == (
                    label["relative_gain_end_ms"] if label else None
                )
                if point["gainM"] is not None:
                    computed += 1
                    assert point["gainStatus"] == "computed"
                    assert (
                        point["gainEndMs"] == timestamp
                        and timestamp - point["gainStartMs"] == 30000
                    )
    assert len(checked) == len(points) == report["points"]
    assert len(wind_checked) == len(winds)
    assert computed == report["counts"].get("gain:computed", 0)
    assert race["analysis"]["reference"] == report["reference"]
    return dict(points=len(checked), gains=computed, wind_frames=len(winds))


def verify_library(local):
    local = Path(local)
    catalog = json.loads((local / "catalog.json").read_text(encoding="utf-8"))
    directory = local / "library" / catalog["generation"]
    report = json.loads((directory / "report.json").read_text(encoding="utf-8"))
    for name, expected in report["source_sha256"].items():
        assert digest(Path(report["dataset"]) / name) == expected, name
    total = dict(races=0, points=0, gains=0, wind_frames=0)
    for entry in catalog["races"]:
        detail = report["races"][entry["id"]]
        if entry["status"] != "analysis_ready" or "evidence_file" not in detail:
            continue
        counts = verify_race(directory / f"{entry['id']}.json", detail)
        total["races"] += 1
        for key, value in counts.items():
            total[key] += value
        print(
            f"Verificada {total['races']}: {entry['event']} · {entry['name']}",
            flush=True,
        )
    print(json.dumps(total, indent=2))
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).resolve().parents[1] / ".local"
    )
    args = parser.parse_args()
    verify_library(args.output)
