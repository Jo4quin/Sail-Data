"""Estimated ranks within one explicitly selected fleet/leg/time snapshot."""

import math
from bisect import bisect_right

from sail_data.gps import distance_and_bearing
from sail_data.wind import update_upwind_wind


def _point(value):
    try:
        lat, lon = map(float, value)
        if math.isfinite(lat) and math.isfinite(lon):
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return lat, lon
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def _project(point, anchor):
    distance, bearing = distance_and_bearing(anchor, point)
    angle = math.radians(bearing or 0)
    return distance * math.sin(angle), distance * math.cos(angle)


def rank_leg_snapshot(records, *, comparison_group, leg_type, wind_from_deg=None):
    """Return copied rows with competition ranks (1, 1, 3) and metric gaps.

    Caller selects one competing fleet, leg and exact timestamp from prepared
    telemetry. No temporal interpolation, wind inference or cross-leg ranking.
    Every usable row must share the same effective origin/destination geometry.
    Types: upwind (wind FROM bearing), reach (course axis), downwind (distance
    to destination point/finite gate segment). Higher rank_score_m is better.
    Ranks describe the available subset, not official results or predicted ranks.
    """
    methods = {
        "upwind": "wind_projection",
        "reach": "course_projection",
        "downwind": "control_distance",
    }
    if leg_type not in methods:
        raise ValueError("leg_type must be upwind, reach or downwind")
    if not isinstance(comparison_group, str) or not comparison_group.strip():
        raise ValueError("comparison_group must identify the selected fleet")
    if wind_from_deg is not None:
        if (
            isinstance(wind_from_deg, bool)
            or not isinstance(wind_from_deg, (int, float))
            or not math.isfinite(wind_from_deg)
        ):
            raise ValueError("wind_from_deg must be a finite numeric bearing")
        if leg_type != "upwind":
            raise ValueError("Wind is only used by the upwind ranking method")
        wind_from_deg %= 360

    output, geometry, seen, context = [], None, set(), None
    for original in records:
        key = tuple(
            original.get(k)
            for k in ("race_id", "route_id", "leg_index", "timestamp_ms")
        )
        if (
            not all(isinstance(v, str) and v for v in key[:2])
            or type(key[2]) is not int
            or key[2] < 0
            or type(key[3]) is not int
            or original.get("leg_status") != "assigned"
        ):
            raise ValueError("Expected identified rows with an assigned leg")
        if context is not None and key != context:
            raise ValueError("Expected one race, route, leg and exact timestamp")
        context = key
        boat = original.get("competitor_id")
        if not isinstance(boat, str) or not boat or boat in seen:
            raise ValueError("Expected one identified observation per competitor")
        seen.add(boat)
        row = {
            **original,
            "leg_rank": None,
            "rank_status": "unavailable_geometry",
            "rank_method": methods[leg_type],
            "rank_comparison_group": comparison_group,
            "rank_wind_from_deg": wind_from_deg,
            "rank_score_m": None,
            "rank_gap_to_leader_m": None,
            "rank_gap_to_next_ahead_m": None,
        }
        output.append(row)
        if row.get("geometry_status") != "available":
            continue
        controls = []
        for side in ("origin", "destination"):
            values = row.get(f"geometry_{side}_points")
            if not isinstance(values, (list, tuple)) or len(values) not in (1, 2):
                break
            points = tuple(_point(p) for p in values)
            if None in points:
                break
            controls.append(points)
        if len(controls) != 2:
            row["rank_status"] = "invalid_control_geometry"
            continue
        signature = tuple(controls)
        if geometry is not None and signature != geometry:
            raise ValueError("Snapshot boats must share effective control geometry")
        geometry = signature
        position = _point((row.get("latitude_clean"), row.get("longitude_clean")))
        if position is None:
            row["rank_status"] = "invalid_boat_position"
            continue
        origin, destination = controls
        a = [_project(p, origin[0]) for p in origin]
        b = [_project(p, origin[0]) for p in destination]
        ax, ay = (sum(p[j] for p in a) / len(a) for j in (0, 1))
        bx, by = (sum(p[j] for p in b) / len(b) for j in (0, 1))
        px, py = _project(position, origin[0])
        length = math.hypot(bx - ax, by - ay)
        if length < 1e-8:
            row["rank_status"] = "zero_length_leg"
            continue
        if leg_type == "upwind":
            if wind_from_deg is None:
                row["rank_status"] = "missing_wind"
                continue
            angle = math.radians(wind_from_deg)
            score = (px - ax) * math.sin(angle) + (py - ay) * math.cos(angle)
        elif leg_type == "reach":
            score = ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / length
        else:
            sx, sy = b[0]
            ex, ey = b[-1]
            segment_sq = (ex - sx) ** 2 + (ey - sy) ** 2
            fraction = (
                min(
                    1,
                    max(
                        0, ((px - sx) * (ex - sx) + (py - sy) * (ey - sy)) / segment_sq
                    ),
                )
                if segment_sq
                else 0
            )
            score = -math.hypot(
                px - sx - fraction * (ex - sx), py - sy - fraction * (ey - sy)
            )
        row.update(rank_score_m=score, rank_status="ranked")

    scores = sorted(r["rank_score_m"] for r in output if r["rank_status"] == "ranked")
    for row in output:
        row.update(rank_snapshot_boats=len(output), rank_compared_boats=len(scores))
        if row["rank_status"] != "ranked":
            continue
        score = row["rank_score_m"]
        index = bisect_right(scores, score)
        row.update(
            leg_rank=1 + len(scores) - index,
            rank_gap_to_leader_m=scores[-1] - score,
            rank_gap_to_next_ahead_m=scores[index] - score
            if index < len(scores)
            else None,
        )
    return output


def rank_upwind_snapshot(
    records,
    *,
    comparison_group,
    previous_wind_state=None,
    min_boats_per_tack=1,
    max_heading_deviation_deg=20.0,
    min_speed_mps=0.5,
):
    """Update wind and rank the same upwind snapshot with provenance.

    Returns {wind: shared estimate/support report, rows: ranked observations}.
    Caller declares that this is an upwind leg. The existing geometry supplies
    the provisional wind before a bisector is available. Pass the returned
    wind['state'] to the next call for this same fleet/race/route/leg.
    """
    records = list(records)
    checked = rank_leg_snapshot(
        records, comparison_group=comparison_group, leg_type="upwind"
    )
    eligible = [r for r in checked if r["rank_status"] == "missing_wind"]
    axis = None
    axis_reference = None
    if eligible:
        reference = eligible[0]
        origin = reference["geometry_origin_points"]
        a = [_project(_point(p), _point(origin[0])) for p in origin]
        b = [
            _project(_point(p), _point(origin[0]))
            for p in reference["geometry_destination_points"]
        ]
        dx, dy = (
            sum(p[j] for p in b) / len(b) - sum(p[j] for p in a) / len(a)
            for j in (0, 1)
        )
        axis = math.degrees(math.atan2(dx, dy)) % 360
        axis_reference = {
            field: reference.get(field)
            for field in (
                "source_record",
                "geometry_origin_points",
                "geometry_destination_points",
                "geometry_origin_source_records",
                "geometry_destination_source_records",
                "geometry_origin_source",
                "geometry_destination_source",
                "geometry_uses_estimated_controls",
            )
        }
    wind = update_upwind_wind(
        records,
        comparison_group=comparison_group,
        upwind_axis_deg=axis,
        previous_state=previous_wind_state,
        min_boats_per_tack=min_boats_per_tack,
        max_heading_deviation_deg=max_heading_deviation_deg,
        min_speed_mps=min_speed_mps,
    )
    wind.update(
        comparison_group=comparison_group,
        snapshot_boats=len(records),
        axis_reference=axis_reference,
    )
    ranked = rank_leg_snapshot(
        records,
        comparison_group=comparison_group,
        leg_type="upwind",
        wind_from_deg=wind["wind_from_deg"],
    )
    for row in ranked:
        row.update(
            rank_wind_source=wind["source"],
            rank_wind_status=wind["status"],
            rank_wind_support_boats=wind["used_boats"],
            rank_wind_age_s=wind.get("wind_age_s"),
            rank_wind_calibration_age_s=wind.get("calibration_age_s"),
        )
    return {"wind": wind, "rows": ranked}
