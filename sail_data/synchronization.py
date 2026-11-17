"""Retrospective one-second sampling, distinct from GPS error repair."""

import math
from bisect import bisect_left
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import UTC, datetime, timedelta

from sail_data.course_geometry import GEOMETRY_FIELDS
from sail_data.gps import distance_and_bearing
from sail_data.normalization import KMH_PER_KNOT


def _position(row):
    lat, lon = row.get("latitude_clean"), row.get("longitude_clean")
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in (lat, lon)):
        return None
    return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None


def _same_leg(a, b):
    return (
        a.get("leg_status") == b.get("leg_status") == "assigned"
        and type(a.get("leg_index")) is int
        and a["leg_index"] >= 0
        and all(
            a.get(k) == b.get(k)
            for k in ("leg_index", "leg_start_timestamp_ms", "leg_end_timestamp_ms")
        )
    )


def synchronize_positions(records, *, max_gap_ms=10000):
    """Sample one prepared race/route, each boat within its observed time range.

    Adjacent input observations are the only anchors; never skip invalid rows,
    cross a control passing/segment, extrapolate or recursively use new samples.
    Missing seconds remain explicit. Original input is untouched. Geometry is
    cleared for recomputation at common times. Speeds/courses describe the last
    usable one-second displacement, not an instantaneous heading measurement.
    """
    if type(max_gap_ms) is not int or max_gap_ms <= 0:
        raise ValueError("max_gap_ms must be a positive integer")
    records = list(records)
    source_times = {}
    groups, seen, scope = defaultdict(list), set(), None
    for row in records:
        context = (row.get("race_id"), row.get("route_id"))
        boat, timestamp = row.get("competitor_id"), row.get("timestamp_ms")
        if (
            not all(isinstance(v, str) and v for v in (*context, boat))
            or type(timestamp) is not int
        ):
            raise ValueError(
                "Expected identified race/route/boat and integer timestamp"
            )
        if scope is not None and context != scope:
            raise ValueError("Expected one race/route")
        scope = context
        key = (boat, timestamp)
        if key in seen:
            raise ValueError(
                "Duplicate competitor timestamp; resolve before synchronization"
            )
        if type(row.get("source_record")) is not int or row["source_record"] < 2:
            raise ValueError("Expected original CSV source_record >= 2")
        if row["source_record"] in source_times:
            raise ValueError("Expected unique original CSV source records")
        source_times[row["source_record"]] = timestamp
        seen.add(key)
        groups[boat].append(row)
    output, counts = [], Counter(input_rows=len(records))
    reasons = Counter()
    for boat, originals in sorted(groups.items()):
        originals = sorted(originals, key=lambda r: r["timestamp_ms"])
        times = [r["timestamp_ms"] for r in originals]
        previous = None
        for timestamp in range(-(-times[0] // 1000) * 1000, times[-1] + 1, 1000):
            index = bisect_left(times, timestamp)
            exact = times[index] == timestamp
            anchors = [originals[index]] if exact else originals[index - 1 : index + 1]
            a, b = anchors[0], anchors[-1]
            gap = b["timestamp_ms"] - a["timestamp_ms"]
            point, reason = _position(a), None
            if exact:
                row = deepcopy(a)
                if point is None:
                    reason = "invalid_observed_position"
            else:
                row = dict.fromkeys(a)
                # Copy context only: never carry old telemetry, quality or geometry
                # values into a synthetic measurement at a different time.
                for key in (
                    "race_id",
                    "route_id",
                    "competitor_id",
                    "event_id",
                    "segment_id",
                ):
                    row[key] = a.get(key)
                same_leg = _same_leg(a, b)
                if same_leg:
                    for key in a:
                        if key.startswith("leg_") or key == "next_control_id":
                            row[key] = deepcopy(a[key])
                else:
                    row.update(leg_status="synchronization_missing_leg", leg_index=None)
                if gap > max_gap_ms:
                    reason = "gap_over_limit"
                elif not same_leg:
                    reason = (
                        "control_passing"
                        if a.get("leg_status") == b.get("leg_status") == "assigned"
                        else "unassigned_leg"
                    )
                elif a.get("segment_id") != b.get("segment_id"):
                    reason = "segment_boundary"
                elif point is None or _position(b) is None:
                    reason = "invalid_anchor_position"
                if reason:
                    point = None
                else:
                    fraction = (timestamp - a["timestamp_ms"]) / gap
                    end = _position(b)
                    # Linear local interpolation with longitude unwrapped across 180°.
                    dlon = (end[1] - point[1] + 180) % 360 - 180
                    point = (
                        point[0] + fraction * (end[0] - point[0]),
                        (point[1] + fraction * dlon + 180) % 360 - 180,
                    )
            position_refs = sorted(
                {
                    ref
                    for anchor in anchors
                    for ref in (
                        anchor.get("gps_position_reference_records")
                        or [anchor["source_record"]]
                    )
                }
            )
            repair = any(
                anchor.get("gps_position_quality") != "observed" for anchor in anchors
            )
            available_at = (
                max(
                    [r["timestamp_ms"] for r in anchors]
                    + [source_times[ref] for ref in position_refs]
                )
                if point is not None
                and all(ref in source_times for ref in position_refs)
                else None
            )
            uses_future = available_at > timestamp if available_at is not None else None
            row.update(dict.fromkeys(GEOMETRY_FIELDS))
            row.update(
                timestamp_ms=timestamp,
                timestamp_utc_normalized=(
                    datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=timestamp)
                )
                .isoformat(timespec="milliseconds")
                .replace("+00:00", "Z"),
                latitude_clean=None if point is None else point[0],
                longitude_clean=None if point is None else point[1],
                sync_position_status="missing"
                if point is None
                else "observed"
                if exact
                else "interpolated",
                sync_missing_reason=reason,
                sync_source_records=[r["source_record"] for r in anchors],
                sync_anchor_timestamps_ms=[r["timestamp_ms"] for r in anchors],
                sync_anchor_gap_ms=gap,
                sync_position_uses_future_data=uses_future,
                sync_position_available_at_ms=available_at,
                sync_position_uses_gps_repair=repair if point is not None else None,
                sync_original_gps_course_deg=a.get("gps_course_deg") if exact else None,
                sync_original_gps_speed_mps=a.get("gps_speed_mps") if exact else None,
                gps_position_reference_records=position_refs
                if point is not None
                else [],
                gps_position_quality=(
                    a.get("gps_position_quality") if exact else "interpolated_time"
                )
                if point is not None
                else "unavailable",
                gps_distance_m=None,
                gps_speed_kmh=None,
                gps_speed_mps=None,
                gps_speed_knots=None,
                gps_course_deg=None,
                gps_uses_reconstructed_positions=None,
                sync_kinematic_source_records=[],
                sync_kinematics_uses_future_data=False,
                sync_kinematics_available_at_ms=None,
                interval_usable=False,
                delta_t_ms=None if previous is None else 1000,
                delta_t_s=None if previous is None else 1,
            )
            if not exact:
                row["source_record"] = None
                if a.get("seconds_from_start") is not None:
                    row["seconds_from_start"] = (
                        a["seconds_from_start"] + (timestamp - a["timestamp_ms"]) / 1000
                    )
                if row.get("leg_start_timestamp_ms") is not None:
                    row["leg_elapsed_s"] = (
                        timestamp - row["leg_start_timestamp_ms"]
                    ) / 1000
            if (
                point is not None
                and previous is not None
                and _position(previous) is not None
                and _same_leg(previous, row)
                and previous.get("segment_id") == row.get("segment_id")
            ):
                distance, bearing = distance_and_bearing(_position(previous), point)
                available_times = [
                    available_at,
                    previous["sync_position_available_at_ms"],
                ]
                kinematics_available_at = (
                    max(available_times) if None not in available_times else None
                )
                row.update(
                    interval_usable=True,
                    gps_distance_m=distance,
                    gps_course_deg=bearing,
                    gps_speed_mps=distance,
                    gps_speed_kmh=distance * 3.6,
                    gps_speed_knots=distance * 3.6 / KMH_PER_KNOT,
                    gps_uses_reconstructed_positions=repair
                    or previous["sync_position_uses_gps_repair"],
                    sync_kinematic_source_records=sorted(
                        set(position_refs + previous["gps_position_reference_records"])
                    ),
                    sync_kinematics_available_at_ms=kinematics_available_at,
                    sync_kinematics_uses_future_data=(
                        kinematics_available_at > timestamp
                    )
                    if kinematics_available_at is not None
                    else None,
                )
            output.append(row)
            counts[row["sync_position_status"]] += 1
            counts["kinematics_available"] += row["interval_usable"]
            if reason:
                reasons[reason] += 1
            previous = row
    counts["output_rows"] = len(output)
    counts["off_grid_input_rows"] = sum(r["timestamp_ms"] % 1000 != 0 for r in records)
    return sorted(output, key=lambda r: (r["timestamp_ms"], r["competitor_id"])), {
        "method": "one_second_linear_positions",
        "mode": "retrospective",
        "parameters": {"step_ms": 1000, "max_anchor_gap_ms": max_gap_ms},
        "counts": dict(counts),
        "missing_reasons": dict(reasons),
    }
