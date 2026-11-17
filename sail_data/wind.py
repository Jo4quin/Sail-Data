"""Experimental wind-FROM estimate from balanced upwind tack representatives."""

import math
from collections import Counter
from copy import deepcopy
from statistics import median


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def estimate_upwind_wind(
    records,
    *,
    upwind_axis_deg,
    min_boats_per_tack=3,
    max_heading_deviation_deg=20.0,
    min_speed_mps=0.5,
):
    """Estimate a shared direction for one explicitly upwind leg/time snapshot.

    Use cleaned GPS courses, one observation per boat. The course axis only
    partitions forward courses into two candidate tacks; it is never a fallback
    wind direction. Robust medians of unwrapped angular offsets receive equal
    weight. Parameters are experimental quality gates, not physical guarantees.
    No history, future samples, interpolation or automatic leg classification.
    """
    if type(min_boats_per_tack) is not int or min_boats_per_tack < 1:
        raise ValueError("min_boats_per_tack must be a positive integer")
    deviation, speed_limit = _number(max_heading_deviation_deg), _number(min_speed_mps)
    if deviation is None or not 0 < deviation < 90:
        raise ValueError("max_heading_deviation_deg must be between 0 and 90")
    if speed_limit is None or speed_limit < 0:
        raise ValueError("min_speed_mps must be finite and nonnegative")
    axis = _number(upwind_axis_deg)
    if upwind_axis_deg is not None and axis is None:
        raise ValueError("upwind_axis_deg must be a finite bearing or None")
    axis = None if axis is None else axis % 360
    records = list(records)
    context, seen = None, set()
    for row in records:
        key = tuple(
            row.get(k) for k in ("race_id", "route_id", "leg_index", "timestamp_ms")
        )
        if (
            not all(isinstance(v, str) and v for v in key[:2])
            or type(key[2]) is not int
            or key[2] < 0
            or type(key[3]) is not int
            or row.get("leg_status") != "assigned"
            or (context is not None and context != key)
        ):
            raise ValueError("Expected one assigned race/route/leg/exact timestamp")
        context = key
        boat = row.get("competitor_id")
        if not isinstance(boat, str) or not boat or boat in seen:
            raise ValueError("Expected one identified observation per competitor")
        seen.add(boat)
    result = {
        "status": "missing_upwind_axis"
        if axis is None
        else "insufficient_tack_support",
        "method": "balanced_tack_medians_bisector",
        "wind_from_deg": None,
        "upwind_axis_deg": axis,
        "context": context,
        "heading_field": "gps_course_deg",
        "parameters": {
            "min_boats_per_tack": min_boats_per_tack,
            "max_heading_deviation_deg": deviation,
            "min_speed_mps": speed_limit,
        },
        "input_boats": len(records),
        "used_boats": 0,
        "tack_separation_deg": None,
        "tacks": [],
        "excluded": [],
        "excluded_counts": {},
    }
    groups = {"left_of_axis": [], "right_of_axis": []}
    for row in sorted(records, key=lambda r: r["competitor_id"]):
        heading, speed = (
            _number(row.get("gps_course_deg")),
            _number(row.get("gps_speed_mps")),
        )
        reason = None
        if axis is None:
            reason = "missing_upwind_axis"
        elif row.get("interval_usable") is not True:
            reason = "unusable_interval"
        elif row.get("gps_uses_reconstructed_positions") is not False:
            reason = "reconstructed_or_unknown_positions"
        elif heading is None:
            reason = "missing_or_invalid_course"
        elif speed is None or speed <= 0 or speed < speed_limit:
            reason = "missing_invalid_or_low_speed"
        else:
            offset = (heading - axis + 180) % 360 - 180
            if not -90 < offset < 90 or offset == 0:
                reason = "not_a_forward_tack_course"
        reference = {
            "competitor_id": row["competitor_id"],
            "source_record": row.get("source_record"),
            "gps_position_reference_records": row.get("gps_position_reference_records"),
        }
        if "sync_kinematic_source_records" in row:
            reference.update(
                sync_kinematic_source_records=row["sync_kinematic_source_records"],
                sync_kinematics_uses_future_data=row[
                    "sync_kinematics_uses_future_data"
                ],
                sync_position_status=row["sync_position_status"],
                sync_kinematics_available_at_ms=row["sync_kinematics_available_at_ms"],
            )
        if reason:
            result["excluded"].append({**reference, "reason": reason})
        else:
            side = "left_of_axis" if offset < 0 else "right_of_axis"
            groups[side].append({**reference, "offset_deg": offset})

    for side, members in groups.items():
        # The offset interval unwraps the compass seam before taking the median.
        # Recompute after trimming until all retained headings meet the gate.
        while members:
            center = median(p["offset_deg"] for p in members)
            kept = []
            for member in members:
                if abs(member["offset_deg"] - center) <= deviation:
                    kept.append(member)
                else:
                    result["excluded"].append({**member, "reason": "heading_outlier"})
            if len(kept) == len(members):
                break
            members = kept
        center = median(p["offset_deg"] for p in members) if members else None
        result["tacks"].append(
            {
                "side": side,
                "boats": len(members),
                "offset_deg": center,
                "representative_course_deg": None
                if center is None
                else (axis + center) % 360,
                "max_deviation_deg": max(
                    (abs(p["offset_deg"] - center) for p in members), default=None
                ),
                "members": members,
            }
        )
    result["excluded"].sort(key=lambda p: p["competitor_id"])
    result["excluded_counts"] = dict(Counter(p["reason"] for p in result["excluded"]))
    if axis is None or any(t["boats"] < min_boats_per_tack for t in result["tacks"]):
        return result
    left, right = (t["offset_deg"] for t in result["tacks"])
    separation = right - left
    result["tack_separation_deg"] = separation
    # Do not force a narrow single cloud straddling the axis into two tacks.
    if separation <= 2 * deviation:
        result["status"] = "tacks_not_separated"
        return result
    result.update(
        status="estimated",
        wind_from_deg=(axis + (left + right) / 2) % 360,
        used_boats=sum(t["boats"] for t in result["tacks"]),
    )
    return result


def update_upwind_wind(
    records,
    *,
    comparison_group,
    upwind_axis_deg,
    previous_state=None,
    min_boats_per_tack=1,
    max_heading_deviation_deg=20.0,
    min_speed_mps=0.5,
):
    """Update one declared upwind leg, using only this snapshot and past state.

    Start with the course axis; update with a bisector when both tacks qualify;
    otherwise hold the last calibrated wind. Accumulate a circular average of
    fresh bisectors, one vote per timestamp, separately for this leg.
    State is scoped to one
    fleet/race/route/leg and strictly increasing time. No mutation or future scan.
    """
    if not isinstance(comparison_group, str) or not comparison_group.strip():
        raise ValueError("comparison_group must identify the selected fleet")
    axis = _number(upwind_axis_deg)
    if upwind_axis_deg is not None and axis is None:
        raise ValueError("upwind_axis_deg must be a finite bearing or None")
    axis = None if axis is None else axis % 360
    previous = deepcopy(previous_state)
    calibration = None
    if previous is not None:
        if (
            not isinstance(previous, dict)
            or type(previous.get("timestamp_ms")) is not int
            or (
                previous.get("wind_from_deg") is not None
                and _number(previous["wind_from_deg"]) is None
            )
        ):
            raise ValueError("Invalid previous wind state")
        calibration = previous.get("calibration")
        if calibration is not None:
            if (
                not isinstance(calibration, dict)
                or type(calibration.get("timestamp_ms")) is not int
                or calibration["timestamp_ms"] > previous["timestamp_ms"]
                or previous.get("wind_from_deg") is None
                or not isinstance(calibration.get("tack_offsets_deg"), dict)
                or any(
                    _number(calibration["tack_offsets_deg"].get(side)) is None
                    for side in ("left_of_axis", "right_of_axis")
                )
            ):
                raise ValueError("Invalid wind calibration")
    # Follow the moving wind reference after calibration, not a fixed course
    # axis that would misclassify tacks as the wind gradually shifts.
    partition_axis = previous["wind_from_deg"] if calibration is not None else axis
    result = estimate_upwind_wind(
        records,
        upwind_axis_deg=partition_axis,
        min_boats_per_tack=min_boats_per_tack,
        max_heading_deviation_deg=max_heading_deviation_deg,
        min_speed_mps=min_speed_mps,
    )
    context = result["context"]
    if context is None:
        if previous is not None:
            raise ValueError("A nonempty snapshot is required to advance wind state")
        result.update(
            source="unavailable", state=None, comparison_group=comparison_group
        )
        return result
    scope = [comparison_group, *context[:3]]
    timestamp = context[3]
    if previous is not None and (
        previous.get("scope") != scope or timestamp <= previous["timestamp_ms"]
    ):
        raise ValueError(
            "Wind state must belong to the same fleet/leg and an earlier time"
        )
    if previous is not None and "average" not in previous:
        raise ValueError("Replay wind from the beginning: state lacks average history")
    average = (
        previous["average"]
        if previous
        else {
            "samples": 0,
            "sum_sin": 0.0,
            "sum_cos": 0.0,
            "first_timestamp_ms": None,
            "last_timestamp_ms": None,
            "wind_from_deg": None,
            "status": "no_samples",
        }
    )
    snapshot_status = result["status"]
    source, last_update = "unavailable", None
    if snapshot_status == "estimated":
        source, last_update = "estimated_tack_bisector", timestamp
        angle = math.radians(result["wind_from_deg"])
        average["sum_sin"] += math.sin(angle)
        average["sum_cos"] += math.cos(angle)
        average["samples"] += 1
        if average["first_timestamp_ms"] is None:
            average["first_timestamp_ms"] = timestamp
        average["last_timestamp_ms"] = timestamp
        ambiguous = (
            math.hypot(average["sum_sin"], average["sum_cos"]) / average["samples"]
            < 1e-12
        )
        average["wind_from_deg"] = (
            None
            if ambiguous
            else (
                math.degrees(math.atan2(average["sum_sin"], average["sum_cos"])) + 360
            )
            % 360
        )
        average["status"] = "ambiguous_direction" if ambiguous else "available"
        calibration = {
            "timestamp_ms": timestamp,
            "wind_from_deg": result["wind_from_deg"],
            "tack_offsets_deg": {
                t["side"]: (
                    t["representative_course_deg"] - result["wind_from_deg"] + 180
                )
                % 360
                - 180
                for t in result["tacks"]
            },
            "tacks": deepcopy(result["tacks"]),
        }
    elif calibration is None:
        if axis is not None:
            result.update(
                wind_from_deg=axis, status="approximated", method="course_axis_fallback"
            )
            source, last_update = "course_axis", timestamp
    else:
        result.update(
            wind_from_deg=previous["wind_from_deg"],
            status="held",
            method="carried_wind",
        )
        source = "held_previous"
        last_update = previous.get("last_update_timestamp_ms")
    state = {
        "scope": scope,
        "timestamp_ms": timestamp,
        "wind_from_deg": result["wind_from_deg"],
        "last_update_timestamp_ms": last_update,
        "calibration": calibration,
        "average": average,
    }
    result.update(
        source=source,
        snapshot_status=snapshot_status,
        comparison_group=comparison_group,
        upwind_axis_deg=axis,
        course_axis_deg=axis,
        partition_axis_deg=partition_axis,
        wind_age_s=None if last_update is None else (timestamp - last_update) / 1000,
        calibration_age_s=None
        if calibration is None
        else (timestamp - calibration["timestamp_ms"]) / 1000,
        state=state,
        average=deepcopy(average),
    )
    return result
