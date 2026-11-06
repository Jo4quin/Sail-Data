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
from sail_data.control_estimation import (
    estimate_control_references,
    qualify_control_references,
    sample_control_passages,
)
from sail_data.course_geometry import (
    GEOMETRY_FIELDS,
    add_course_features,
    build_control_tracks,
    resolve_control_identities,
)
from sail_data.fleet_ranking import rank_fleet_snapshot
from sail_data.gps import GPS_FIELDS, review_gps
from sail_data.legs import assign_legs
from sail_data.normalization import (
    KMH_PER_KNOT,
    KMH_PER_MPS,
    NORMALIZED_FIELDS,
    normalize_units,
)
from sail_data.synchronization import synchronize_positions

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
    *NORMALIZED_FIELDS,
    *GEOMETRY_FIELDS,
)


def synchronize_fleet(
    records,
    route,
    control_tracks,
    *,
    race_start_ms,
    control_references=(),
    max_gap_ms=10000,
    max_control_age_ms=10000,
):
    """Synchronize a prepared fleet, then rebuild geometry at common timestamps.

    Pass the control references from the original preparation, not estimates
    rebuilt from interpolated samples. Does not run wind or ranking implicitly.
    """
    rows, report = synchronize_positions(records, max_gap_ms=max_gap_ms)
    rows = add_course_features(
        rows,
        route,
        control_tracks,
        race_start_ms=race_start_ms,
        max_control_age_ms=max_control_age_ms,
        control_references=control_references,
    )
    report["geometry_status"] = dict(Counter(r["geometry_status"] for r in rows))
    report["parameters"].update(
        race_start_ms=race_start_ms, max_control_age_ms=max_control_age_ms
    )
    return rows, report


def process_fleet_rankings(
    records,
    *,
    comparison_group,
    reference_upwind_leg,
    upwind_max_deg=60.0,
    downwind_min_deg=120.0,
):
    """Connect wind, leg types and ranks for one prepared fleet/race/route.

    Uses existing exact timestamps, with no resampling or new observations.
    Returns rows in input order and a shared wind/leg report per timestamp.
    This explicit post-processing stage does not change the default CSV schema.
    """
    records = list(records)
    if any(type(r.get("timestamp_ms")) is not int for r in records):
        raise ValueError("Expected integer timestamps for fleet ranking")
    by_key, reports, state = {}, [], None
    for timestamp, snapshot in groupby(
        sorted(records, key=lambda r: r["timestamp_ms"]),
        key=lambda r: r["timestamp_ms"],
    ):
        result = rank_fleet_snapshot(
            snapshot,
            comparison_group=comparison_group,
            reference_upwind_leg=reference_upwind_leg,
            previous_state=state,
            upwind_max_deg=upwind_max_deg,
            downwind_min_deg=downwind_min_deg,
        )
        state = result["state"]
        for row in result["rows"]:
            by_key[(timestamp, row["competitor_id"])] = row
        reports.append(
            {"timestamp_ms": timestamp, "wind": result["wind"], "legs": result["legs"]}
        )
    return [by_key[(r["timestamp_ms"], r["competitor_id"])] for r in records], reports


def process_race(
    records,
    race,
    route,
    passings,
    *,
    gps_percentile=0.95,
    gps_return_ratio=0.1,
    control_positions=(),
    max_control_age_ms=10000,
    control_reference_radius_m=20.0,
):
    """Apply temporal rules, declared-start crop, legs, comparison and speed repair.

    Return retained rows, excluded source rows with reasons, and counts per boat.
    This is retrospective preprocessing, not a complete navigation feature set.
    """
    route = list(route)
    qualify_control_references([], max_radius_m=control_reference_radius_m)
    control_positions, identity_counts = resolve_control_identities(
        control_positions, route
    )
    control_tracks = build_control_tracks(control_positions, race["race_id"])
    control_tracks["counts"].update(
        {"identity:" + k: v for k, v in identity_counts.items()}
    )
    # Validate geometry configuration even when this race has no retained rows.
    add_course_features(
        [], route, control_tracks, max_control_age_ms=max_control_age_ms
    )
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
    candidates.clear()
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
        cleaned = normalize_units(cleaned)
        grouped[boat] = cleaned
    estimation_boats = {
        boat for boat, rows in grouped.items() if rows and not rows[0]["leg_errors"]
    }
    samples = (
        sample_control_passages(
            (row for boat in sorted(estimation_boats) for row in grouped[boat]),
            route,
            (passing for boat in sorted(estimation_boats) for passing in visits[boat]),
        )
        if estimation_boats
        else []
    )
    references = qualify_control_references(
        estimate_control_references(samples), max_radius_m=control_reference_radius_m
    )
    retained = []
    for boat in list(grouped):
        cleaned = grouped.pop(boat)
        cleaned = add_course_features(
            cleaned,
            route,
            control_tracks,
            max_control_age_ms=max_control_age_ms,
            control_references=references,
            race_start_ms=start,
        )
        summary = summaries[boat]
        for row in cleaned:
            summary["geometry:" + row["geometry_status"]] += 1
            summary["geometry_estimated_rows"] += row[
                "geometry_uses_estimated_controls"
            ]
            for side in ("origin", "destination"):
                status = row["geometry_" + side + "_status"]
                if status:
                    summary["geometry_" + side + ":" + status] += 1
                    summary[
                        "geometry_"
                        + side
                        + "_source:"
                        + row["geometry_" + side + "_source"]
                    ] += 1
                    summary[
                        "geometry_"
                        + side
                        + "_decision:"
                        + row["geometry_" + side + "_decision"]
                    ] += 1
            summary["normalization_rows"] += 1
            summary["course:" + row["course_normalization_status"]] += 1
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
            "control_positions": control_tracks["counts"],
            "control_references": references,
            "control_reference_selection_counts": dict(
                Counter(r["selection_status"] for r in references)
            ),
            "boats": [
                {"competitor_id": boat, "counts": dict(counts)}
                for boat, counts in summaries.items()
            ],
        },
    )


def _read_control_blocks(path, race_order):
    """Read one control race at a time in metadata order, preserving CSV refs."""
    previous_rank = -1
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {
            "race_id",
            "positioned_item_id",
            "timestamp_unix_ms",
            "latitude",
            "longitude",
        }
        headers = reader.fieldnames
        if (
            not headers
            or len(set(headers)) != len(headers)
            or not required <= set(headers)
        ):
            raise ValueError("Invalid control positions schema")
        for race_id, block in groupby(
            enumerate(reader, 2), key=lambda item: item[1]["race_id"]
        ):
            if race_id not in race_order or race_order[race_id] <= previous_rank:
                raise ValueError("Control race blocks must follow races.csv order")
            previous_rank = race_order[race_id]
            records = []
            for index, row in block:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"Malformed control CSV record {index}")
                records.append({**row, "source_record": index})
            yield race_id, records


def run_pipeline(
    source,
    output,
    *,
    max_races=None,
    gps_percentile=0.95,
    gps_return_ratio=0.1,
    max_control_age_ms=10000,
    control_reference_radius_m=20.0,
):
    """Read contiguous race blocks, write partial silver and full exclusion ledger."""
    source, output = Path(source).resolve(), Path(output).resolve()
    if output == source or source in output.parents:
        raise ValueError("Output must be outside bronze")
    if max_races is not None and (type(max_races) is not int or max_races < 1):
        raise ValueError("max_races must be a positive integer")
    # Validate detector parameters even if the dataset has no retained rows.
    review_gps([], percentile=gps_percentile, return_ratio=gps_return_ratio)
    qualify_control_references([], max_radius_m=control_reference_radius_m)
    add_course_features(
        [], [], build_control_tracks([], ""), max_control_age_ms=max_control_age_ms
    )
    names = (
        "telemetry.csv.gz",
        "races.csv",
        "routes.csv",
        "control_passings.csv",
        "control_positions.csv.gz",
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
    race_order = {race_id: index for index, race_id in enumerate(races)}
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
        "schema_version": "silver-partial-7-start-reference",
        "processing_mode": "retrospective",
        "source_sha256": hashes,
        "source_manifest": json.loads(
            (source / "manifest.json").read_text("utf-8-sig")
        ),
        "code_sha256": {
            name: hashlib.sha256(
                Path(__file__).with_name(name).read_bytes()
            ).hexdigest()
            for name in (
                "pipeline.py",
                "cleaning.py",
                "legs.py",
                "gps.py",
                "normalization.py",
                "course_geometry.py",
                "control_estimation.py",
            )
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
            "kmh_per_mps": KMH_PER_MPS,
            "kmh_per_knot": KMH_PER_KNOT,
            "course_modulus_deg": 360,
            "max_control_age_ms": max_control_age_ms,
            "control_time_selection": "latest_at_or_before",
            "initial_control_time_selection": "latest_at_or_before_race_start",
            "control_identity_policy": "direct_item_or_control_with_endpoint_index",
            "control_reference_radius_m": control_reference_radius_m,
            "control_reference_min_boats": 5,
            "control_reference_discrepancy_multiplier": 3,
            "control_reference_policy": "point_only_unavailable_or_disagrees",
            "control_reference_temporal_check": "first_last_half_median_distance",
            "geometry_projection": "spherical_azimuthal_equidistant",
            "geometry_anchor": "first_origin_item",
            "geometry_multi_item_reference": "projected_midpoint",
            "geometry_cross_positive": "left_towards_destination",
        },
        "totals": Counter(),
        "control_positions_totals": Counter(),
        "control_reference_selection_totals": Counter(),
        "races": [],
    }
    seen, writers = set(), {}
    with ExitStack() as stack:
        control_blocks = _read_control_blocks(
            source / "control_positions.csv.gz", race_order
        )
        stack.callback(control_blocks.close)
        current_controls = next(control_blocks, None)
        previous_race_rank = -1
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
            if race_order[race_id] <= previous_race_rank:
                raise ValueError("Telemetry race blocks must follow races.csv order")
            previous_race_rank = race_order[race_id]
            while (
                current_controls
                and race_order[current_controls[0]] < previous_race_rank
            ):
                current_controls = next(control_blocks, None)
            control_rows = (
                current_controls[1]
                if current_controls and current_controls[0] == race_id
                else []
            )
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
                control_positions=control_rows,
                max_control_age_ms=max_control_age_ms,
                control_reference_radius_m=control_reference_radius_m,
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
            report["control_positions_totals"].update(summary["control_positions"])
            report["control_reference_selection_totals"].update(
                summary["control_reference_selection_counts"]
            )
            print(
                f"Processed {len(seen)} races; {summary['counts']['input_rows']} rows",
                flush=True,
            )
        if max_races is None:
            # Check trailing control blocks too, including duplicate race blocks.
            for _ in control_blocks:
                pass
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
    parser.add_argument("--max-control-age-ms", type=int, default=10000)
    parser.add_argument("--control-reference-radius-m", type=float, default=20.0)
    args = parser.parse_args()
    result = run_pipeline(
        args.source,
        args.output,
        max_races=args.max_races,
        gps_percentile=args.gps_percentile,
        gps_return_ratio=args.gps_return_ratio,
        max_control_age_ms=args.max_control_age_ms,
        control_reference_radius_m=args.control_reference_radius_m,
    )
    print(json.dumps(result["totals"], sort_keys=True))
