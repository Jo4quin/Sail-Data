"""Integrate current preprocessing steps into a reproducible partial silver table."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import UTC, datetime
from itertools import groupby, islice
from pathlib import Path

from sail_data.cleaning import (
    prepare_trajectory,
    reconstruct_speeds,
)
from sail_data.gps import GPS_FIELDS, review_gps
from sail_data.legs import assign_legs

ADDED_FIELDS = (
    "source_record",
    "timestamp_ms",
    "speed_kmh_parsed",
    "speed_input_issue",
    "delta_t_ms",
    "segment_id",
    "interval_usable",
    "seconds_from_start",
    "route_id",
    "leg_index",
    "leg_status",
    "leg_errors",
    "leg_start_timestamp_ms",
    "leg_end_timestamp_ms",
    "next_control_id",
    "leg_elapsed_s",
    "leg_passing_source_records",
    "leg_route_source_records",
    "leg_assignment_mode",
    *GPS_FIELDS,
    "speed_suspect",
    "speed_kmh_clean",
    "speed_quality",
    "speed_reference_records",
    "speed_uses_future_data",
)


def process_race(
    records, race, route, passings, *, gps_percentile=0.95, gps_return_ratio=0.1
):
    """Apply temporal rules, declared-start crop, legs, comparison and speed repair.

    Return retained rows, excluded source rows with reasons, and counts per boat.
    This is retrospective preprocessing, not a complete navigation feature set.
    """
    groups, visits = defaultdict(list), defaultdict(list)
    for row in records:
        if row["race_id"] != race["race_id"]:
            raise ValueError("Telemetry and race metadata disagree")
        groups[row["competitor_id"]].append(row)
    for passing in passings:
        if passing["race_id"] != race["race_id"]:
            raise ValueError("Passing and race metadata disagree")
        visits[passing["competitor_id"]].append(passing)
    start, start_error = None, None
    raw_start = race.get("race_start_utc", "")
    if not raw_start or not raw_start.strip():
        start_error = "missing_race_start"
    else:
        try:
            declared = datetime.fromisoformat(raw_start.replace("Z", "+00:00"))
            if declared.utcoffset() is None:
                raise ValueError
            offset = declared - datetime(1970, 1, 1, tzinfo=UTC)
            microseconds = (
                offset.days * 86400 + offset.seconds
            ) * 1000000 + offset.microseconds
            if microseconds % 1000:
                raise ValueError
            start = microseconds // 1000
        except (ValueError, OverflowError):
            start_error = "invalid_race_start"
    candidates, excluded, summaries = [], [], {}
    for boat in sorted(groups):
        raw = groups[boat]
        summary = Counter(
            input_rows=len(raw),
            retained_rows=0,
            excluded_rows=0,
            suspect_rows=0,
            speed_available_rows=0,
        )
        summaries[boat] = summary
        if start_error:
            selected, rejected = [], [(row, start_error) for row in raw]
        else:
            prepared = prepare_trajectory(raw)
            reason = prepared["exclusion_reason"]
            if reason:
                selected, rejected = [], [(row, reason) for row in raw]
            else:
                selected = [
                    r for r in prepared["rows"] if r["timestamp_ms"] >= start - 30000
                ]
                rejected = [
                    (row, "before_prestart_window")
                    for row in raw
                    if int(row["timestamp_unix_ms"]) < start - 30000
                ]
        for row, reason in rejected:
            excluded.append({**row, "exclusion_reason": reason})
            summary["excluded:" + reason] += 1
            summary["excluded_rows"] += 1
        if selected:
            selected[0].update(delta_t_ms=None, interval_usable=False)
            for row in selected:
                row["seconds_from_start"] = (row["timestamp_ms"] - start) / 1000
            candidates.extend(assign_legs(selected, route, visits[boat]))
    grouped = defaultdict(list)
    for row in candidates:
        grouped[row["competitor_id"]].append(row)
    retained = []
    for boat, rows in grouped.items():
        reviewed = review_gps(
            rows, percentile=gps_percentile, return_ratio=gps_return_ratio
        )
        cleaned = reconstruct_speeds(reviewed)
        for i, row in enumerate(cleaned):
            if row["gps_uses_reconstructed_positions"]:
                references = sorted(
                    set(
                        row["gps_position_reference_records"]
                        + cleaned[i - 1]["gps_position_reference_records"]
                    )
                )
                row.update(
                    speed_kmh_clean=row["gps_speed_kmh"],
                    speed_quality="gps_recomputed",
                    speed_reference_records=references,
                    speed_uses_future_data=True,
                )
        summary = summaries[boat]
        for row in cleaned:
            summary["retained_rows"] += 1
            summary["leg:" + row["leg_status"]] += 1
            summary["gps_review:" + row["gps_review_status"]] += 1
            summary["gps_candidates"] += row["gps_candidate"]
            summary["gps_positions_reconstructed"] += (
                row["gps_position_quality"] == "interpolated_isolated_spike"
            )
            summary["gps_kinematics_available"] += row["gps_speed_kmh"] is not None
            summary["speed:" + row["speed_quality"]] += 1
            summary["suspect_rows"] += row["speed_suspect"]
            summary["speed_available_rows"] += row["speed_kmh_clean"] is not None
            summary["speed_uses_future_rows"] += row["speed_uses_future_data"]
        retained.extend(cleaned)
    totals = Counter()
    for counts in summaries.values():
        totals.update(counts)
    totals["excluded_rows"] = len(excluded)
    if totals["input_rows"] != len(retained) + len(excluded):
        raise RuntimeError("Row accounting failed")
    return (
        retained,
        excluded,
        {
            "race_id": race["race_id"],
            "counts": dict(totals),
            "boats": [
                {"competitor_id": boat, "counts": dict(counts)}
                for boat, counts in summaries.items()
            ],
        },
    )


def run_pipeline(
    source, output, *, max_races=None, gps_percentile=0.95, gps_return_ratio=0.1
):
    """Read contiguous race blocks, write partial silver and full exclusion ledger."""
    source, output = Path(source).resolve(), Path(output).resolve()
    if output == source or source in output.parents:
        raise ValueError("Output must be outside bronze")
    if max_races is not None and (type(max_races) is not int or max_races < 1):
        raise ValueError("max_races must be a positive integer")
    # Validate detector parameters even if the dataset has no retained rows.
    review_gps([], percentile=gps_percentile, return_ratio=gps_return_ratio)
    names = (
        "telemetry.csv.gz",
        "races.csv",
        "routes.csv",
        "control_passings.csv",
        "manifest.json",
    )
    hashes = {}
    for name in names:
        with (source / name).open("rb") as stream:
            hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    metadata = {}
    for name in ("races.csv", "routes.csv", "control_passings.csv"):
        with (source / name).open(encoding="utf-8-sig", newline="") as stream:
            metadata[name] = [
                {**row, "source_record": index}
                for index, row in enumerate(csv.DictReader(stream), 2)
            ]
    races = {r["race_id"]: r for r in metadata["races.csv"]}
    if len(races) != len(metadata["races.csv"]):
        raise ValueError("Duplicate race metadata keys")
    routes, passings = defaultdict(list), defaultdict(list)
    for row in metadata["routes.csv"]:
        if row["race_id"] not in races:
            raise ValueError("Route refers to unknown race")
        if row["route_id"] == races[row["race_id"]]["route_id"]:
            routes[row["race_id"]].append(row)
    for row in metadata["control_passings.csv"]:
        if row["race_id"] not in races:
            raise ValueError("Passing refers to unknown race")
        passings[row["race_id"]].append(row)
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "schema_version": "silver-partial-2-gps",
        "processing_mode": "retrospective",
        "source_sha256": hashes,
        "source_manifest": json.loads(
            (source / "manifest.json").read_text("utf-8-sig")
        ),
        "code_sha256": {
            name: hashlib.sha256(
                Path(__file__).with_name(name).read_bytes()
            ).hexdigest()
            for name in ("pipeline.py", "cleaning.py", "legs.py", "gps.py")
        },
        "parameters": {
            "max_races": max_races,
            "gps_percentile": gps_percentile,
            "gps_return_ratio": gps_return_ratio,
            "gps_minimum_intervals": 20,
            "gps_outer_fence_iqr_multiplier": 3,
            "gps_earth_radius_m": 6371008.8,
            "normal_gap_ms": 5000,
            "max_gap_ms": 10000,
            "exclusion_gap_ms": 72000000,
            "prestart_ms": 30000,
        },
        "totals": Counter(),
        "races": [],
    }
    seen, writers = set(), {}
    with ExitStack() as stack:
        streams = {}
        for name in ("telemetry.csv.gz", "excluded.csv.gz"):
            raw = stack.enter_context((output / (name + ".partial")).open("wb"))
            compressed = stack.enter_context(
                gzip.GzipFile(
                    filename="", fileobj=raw, mode="wb", compresslevel=1, mtime=0
                )
            )
            streams[name] = stack.enter_context(
                io.TextIOWrapper(compressed, encoding="utf-8", newline="")
            )
        incoming = stack.enter_context(
            gzip.open(
                source / "telemetry.csv.gz", "rt", encoding="utf-8-sig", newline=""
            )
        )
        reader = csv.DictReader(incoming)
        headers = reader.fieldnames
        if (
            not headers
            or len(set(headers)) != len(headers)
            or not {
                "race_id",
                "competitor_id",
                "timestamp_unix_ms",
                "speed_kmh",
                "latitude",
                "longitude",
            }
            <= set(headers)
            or set(headers) & {*ADDED_FIELDS, "exclusion_reason"}
        ):
            raise ValueError("Invalid or already-enriched telemetry schema")
        report["output_columns"] = {
            "telemetry.csv.gz": headers + list(ADDED_FIELDS),
            "excluded.csv.gz": headers + ["source_record", "exclusion_reason"],
        }
        for name, columns in report["output_columns"].items():
            writers[name] = csv.DictWriter(
                streams[name], fieldnames=columns, lineterminator="\n"
            )
            writers[name].writeheader()
        blocks = groupby(enumerate(reader, 2), key=lambda item: item[1]["race_id"])
        for race_id, records in islice(blocks, max_races):
            if race_id in seen:
                raise ValueError(
                    "Noncontiguous race blocks; no completed report written"
                )
            seen.add(race_id)
            if race_id not in races:
                raise ValueError("Telemetry refers to unknown race")
            rows = []
            for index, row in records:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"Malformed telemetry CSV record {index}")
                rows.append({**row, "source_record": index})
            kept, rejected, summary = process_race(
                rows,
                races[race_id],
                routes[race_id],
                passings[race_id],
                gps_percentile=gps_percentile,
                gps_return_ratio=gps_return_ratio,
            )
            for name, table in (
                ("telemetry.csv.gz", kept),
                ("excluded.csv.gz", rejected),
            ):
                for row in table:
                    writers[name].writerow(
                        {
                            key: json.dumps(value) if isinstance(value, list) else value
                            for key, value in row.items()
                        }
                    )
            report["races"].append(summary)
            report["totals"].update(summary["counts"])
            print(
                f"Processed {len(seen)} races; {summary['counts']['input_rows']} rows",
                flush=True,
            )
    for name, expected in hashes.items():
        with (source / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Source changed during processing: {name}")
    report["output_sha256"] = {}
    for name in streams:
        partial = output / (name + ".partial")
        with partial.open("rb") as stream:
            report["output_sha256"][name] = hashlib.file_digest(
                stream, "sha256"
            ).hexdigest()
        partial.rename(output / name)
    (output / "report.json").write_text(
        json.dumps(
            report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False
        )
        + "\n",
        encoding="utf-8",
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-races", type=int)
    parser.add_argument("--gps-percentile", type=float, default=0.95)
    parser.add_argument("--gps-return-ratio", type=float, default=0.1)
    args = parser.parse_args()
    result = run_pipeline(
        args.source,
        args.output,
        max_races=args.max_races,
        gps_percentile=args.gps_percentile,
        gps_return_ratio=args.gps_return_ratio,
    )
    print(json.dumps(result["totals"], sort_keys=True))
