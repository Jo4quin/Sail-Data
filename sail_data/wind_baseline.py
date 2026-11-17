"""Reproduce the current wind policy on Melilla, without changing the estimator."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import platform
from collections import Counter
from datetime import datetime
from itertools import groupby
from pathlib import Path
from statistics import median

from sail_data.course_geometry import build_control_tracks, resolve_control_identities
from sail_data.fleet_ranking import rank_fleet_snapshot
from sail_data.pipeline import process_race, synchronize_fleet

CASE = {
    "race_id": "d336b280-786c-013f-5e61-04421a259aad",
    "route_id": "d32f0740-786c-013f-5e59-04421a259aad",
    "class_id": "ad23ec30-786c-013f-5b18-04421a259aad",
    "comparison_group": "melilla-race6-optimist",
    "reference_upwind_leg": 0,
    "expected_leg_types": [
        "upwind",
        "reach",
        "downwind",
        "upwind",
        "downwind",
        "reach",
    ],
    "reference_source": "Trainer review documented in docs/synchronization.md",
}


def _hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _race_rows(path, race_id):
    """Read the selected contiguous block, preserving source CSV record numbers.

    This single-race pilot does not validate later blocks in the full dataset.
    """
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        rows = (
            {**row, "source_record": index}
            for index, row in enumerate(csv.DictReader(stream), 2)
        )
        for key, block in groupby(rows, key=lambda row: row["race_id"]):
            if key == race_id:
                return list(block)
    raise ValueError(f"Race {race_id} absent from {path.name}")


def _distribution(values):
    values = sorted(values)
    return {
        "count": len(values),
        "median": median(values) if values else None,
        "p95": values[math.ceil(len(values) * 0.95) - 1] if values else None,
        "max": values[-1] if values else None,
    }


def replay_baseline(records, *, comparison_group, reference_upwind_leg, expected_types):
    """Replay production selection; expected types only score its output.

    Return a compact timeline with full wind evidence (including tack members),
    classification counts, circular changes and hold episodes. No forced labels.
    """
    timeline, state, previous = [], None, None
    sources, classification_counts = Counter(), Counter()
    supports, ages, changes, transitions, holds = [], [], [], [], []
    last_types, hold = {}, None
    row_count, incorrect, classified, unclassified = 0, 0, 0, 0
    boats = set()
    scope = None
    for timestamp, snapshot in groupby(
        sorted(records, key=lambda row: row["timestamp_ms"]),
        key=lambda row: row["timestamp_ms"],
    ):
        snapshot = list(snapshot)
        result = rank_fleet_snapshot(
            snapshot,
            comparison_group=comparison_group,
            reference_upwind_leg=reference_upwind_leg,
            previous_state=state,
        )
        state = result["state"]
        scope = state["scope"]
        wind = result["wind"]
        row_count += len(snapshot)
        boats.update(row["competitor_id"] for row in snapshot)
        sources[wind["source"]] += 1
        if wind["source"] == "estimated_tack_bisector":
            supports.append(wind["used_boats"])
        if wind["wind_age_s"] is not None:
            ages.append(wind["wind_age_s"])
        counts, errors = Counter(), Counter()
        for row in result["rows"]:
            if row.get("leg_status") != "assigned":
                continue
            index = row["leg_index"]
            if index not in expected_types:
                raise ValueError(f"No reviewed type for leg {index}")
            kind = row.get("leg_type")
            if kind is None:
                unclassified += 1
                continue
            counts[index] += 1
            classified += 1
            classification_counts[f"{index}:{kind}"] += 1
            if kind != expected_types[index]:
                errors[index] += 1
                incorrect += 1
        for leg in result["legs"]:
            index, kind = leg["leg_index"], leg["leg_type"]
            if kind is not None:
                if index in last_types and last_types[index] != kind:
                    transitions.append(
                        dict(
                            timestamp_ms=timestamp,
                            leg_index=index,
                            before=last_types[index],
                            after=kind,
                        )
                    )
                last_types[index] = kind
        direction = wind["ins_wind_from_deg"]
        change = None
        if previous is not None and direction is not None:
            old_time, old_direction = previous
            change = (direction - old_direction + 180) % 360 - 180
            changes.append(
                dict(
                    timestamp_ms=timestamp,
                    gap_s=(timestamp - old_time) / 1000,
                    change_deg=change,
                    source=wind["source"],
                    used_boats=wind["used_boats"],
                    reference_leg_index=wind["reference_leg_index"],
                )
            )
        previous = None if direction is None else (timestamp, direction)
        if wind["source"] == "held_previous":
            if hold is None:
                hold = dict(first_held_timestamp_ms=timestamp, samples=0)
            hold.update(
                last_held_timestamp_ms=timestamp,
                last_evaluated_wind_age_s=wind["wind_age_s"],
            )
            hold["samples"] += 1
        elif hold is not None:
            hold["next_nonheld_timestamp_ms"] = timestamp
            holds.append(hold)
            hold = None
        timeline.append(
            dict(
                timestamp_ms=timestamp,
                input_boats=len(snapshot),
                wind=wind,
                ins_change_deg=change,
                legs=result["legs"],
                classified_rows_by_leg=dict(counts),
                incorrect_rows_by_leg=dict(errors),
            )
        )
    if hold is not None:
        hold["next_nonheld_timestamp_ms"] = None
        holds.append(hold)
    if not timeline:
        raise ValueError("No records to replay")
    summary = {
        "scope": scope,
        "input_rows": row_count,
        "boats": len(boats),
        "timestamps": len(timeline),
        "first_timestamp_ms": timeline[0]["timestamp_ms"],
        "last_timestamp_ms": timeline[-1]["timestamp_ms"],
        "wind_sources": dict(sources),
        "bisector_support_boats": _distribution(supports),
        "wind_age_s": _distribution(ages),
        "absolute_ins_changes_deg": _distribution(
            [abs(c["change_deg"]) for c in changes]
        ),
        "largest_ins_changes": sorted(changes, key=lambda c: -abs(c["change_deg"]))[
            :20
        ],
        "hold_episodes": holds,
        "classified_rows": classified,
        "incorrect_classified_rows": incorrect,
        "incorrect_classified_pct": 100 * incorrect / classified
        if classified
        else None,
        "assigned_unclassified_rows": unclassified,
        "classification_counts": dict(classification_counts),
        "classification_transitions": transitions,
        "expected_types_used_for": "evaluation_only",
    }
    return summary, timeline


def run_pilot(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    if output == source or source in output.parents:
        raise ValueError("Output must be outside source data")
    if output.exists():
        raise FileExistsError(output)
    names = (
        "races.csv",
        "boats.csv",
        "classes.csv",
        "routes.csv",
        "control_passings.csv",
        "telemetry.csv.gz",
        "control_positions.csv.gz",
        "manifest.json",
    )
    print("Hashing source data", flush=True)
    hashes = {name: _hash(source / name) for name in names}
    selected = {
        name: _race_rows(source / name, CASE["race_id"])
        for name in names
        if name != "manifest.json"
    }
    if len(selected["races.csv"]) != 1:
        raise ValueError("Expected exactly one race metadata row")
    race = selected["races.csv"][0]
    if race["route_id"] != CASE["route_id"]:
        raise ValueError("Unexpected Melilla route")
    route = [
        row for row in selected["routes.csv"] if row["route_id"] == CASE["route_id"]
    ]
    if sorted(int(row["sequence"]) for row in route) != list(range(7)):
        raise ValueError("Expected the seven reviewed controls")
    fleet = sorted(
        row["competitor_id"]
        for row in selected["boats.csv"]
        if row["class_id"] == CASE["class_id"]
    )
    if len(fleet) != 68 or len(set(fleet)) != 68:
        raise ValueError("Expected 68 distinct Optimist boats")
    fleet_set = set(fleet)
    raw = [
        row
        for row in selected.pop("telemetry.csv.gz")
        if row["competitor_id"] in fleet_set
    ]
    print(f"Preparing {len(raw)} original observations", flush=True)
    prepared, excluded, preparation = process_race(
        raw,
        race,
        route,
        selected["control_passings.csv"],
        control_positions=selected["control_positions.csv.gz"],
    )
    start_ms = int(
        datetime.fromisoformat(
            race["race_start_utc"].replace("Z", "+00:00")
        ).timestamp()
        * 1000
    )
    output.mkdir(parents=True)
    report = {
        "schema_version": "melilla-wind-baseline-1",
        "case": CASE,
        "race": race,
        "fleet": fleet,
        "python_version": platform.python_version(),
        "source_sha256": hashes,
        "source_manifest": json.loads(
            (source / "manifest.json").read_text("utf-8-sig")
        ),
        "code_sha256": {
            p.name: _hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))
        },
        "preparation": preparation,
        "excluded_rows": len(excluded),
        "parameters": {
            "reference_upwind_leg": 0,
            "upwind_max_deg": 60,
            "downwind_min_deg": 120,
            "window_seconds": None,
        },
        "runs": {},
        "limits": [
            "Retrospective preparation; not live inference",
            "Reviewed leg types only evaluate output; they do not select wind support",
            "No instrumental wind or official ranking validation",
            "Single contiguous race block; later dataset blocks not validated",
            "Original and synchronized samples have different timestamp weighting",
        ],
    }
    for name in ("original", "synchronized"):
        if name == "synchronized":
            resolved, _ = resolve_control_identities(
                selected["control_positions.csv.gz"], route
            )
            tracks = build_control_tracks(resolved, CASE["race_id"])
            prepared, sync_report = synchronize_fleet(
                prepared,
                route,
                tracks,
                race_start_ms=start_ms,
                control_references=preparation["control_references"],
            )
            report["synchronization"] = sync_report
        print(f"Replaying {name}: {len(prepared)} rows", flush=True)
        summary, timeline = replay_baseline(
            prepared,
            comparison_group=CASE["comparison_group"],
            reference_upwind_leg=0,
            expected_types=dict(enumerate(CASE["expected_leg_types"])),
        )
        filename = name + "-timeline.json.gz"
        with (output / filename).open("wb") as stream:
            with gzip.GzipFile(
                filename="", fileobj=stream, mode="wb", mtime=0
            ) as packed:
                packed.write(
                    json.dumps(timeline, allow_nan=False, sort_keys=True).encode()
                )
        summary.update(timeline_file=filename, timeline_sha256=_hash(output / filename))
        report["runs"][name] = summary
        del timeline
    if hashes != {name: _hash(source / name) for name in names}:
        raise ValueError("Source changed during replay; no completed report written")
    (output / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(f"Saved {output / 'report.json'}", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Original TracTrac dataset directory")
    parser.add_argument("output", type=Path, help="New diagnostic output directory")
    args = parser.parse_args()
    run_pilot(args.source, args.output)


if __name__ == "__main__":
    main()
