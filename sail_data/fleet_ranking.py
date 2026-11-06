"""Connect temporal upwind estimates, leg classification and per-leg ranks."""

from collections import defaultdict
from copy import deepcopy

from sail_data.leg_types import classify_leg_geometry
from sail_data.ranking import rank_leg_snapshot, rank_upwind_snapshot


def rank_fleet_snapshot(
    records,
    *,
    comparison_group,
    reference_upwind_leg,
    previous_state=None,
    upwind_max_deg=60.0,
    downwind_min_deg=120.0,
):
    """Rank a fleet at one exact time, with boats possibly on different legs.

    The caller confirms a seed upwind leg. Later wind candidates are legs
    classified upwind against the preceding wind, not their own fresh estimate.
    Prefer a current bisector, then a calibrated single tack, then a course axis;
    within the same source prefer more supporting boats and then lower leg index.
    State stays within one fleet/race/route, with increasing timestamps.
    """
    if not isinstance(comparison_group, str) or not comparison_group.strip():
        raise ValueError("comparison_group must identify the selected fleet")
    if type(reference_upwind_leg) is not int or reference_upwind_leg < 0:
        raise ValueError("reference_upwind_leg must be a nonnegative integer")
    limits = dict(upwind_max_deg=upwind_max_deg, downwind_min_deg=downwind_min_deg)
    classify_leg_geometry(None, None, wind_from_deg=None, **limits)
    records = list(records)
    if not records:
        raise ValueError("A nonempty fleet snapshot is required")
    context = tuple(records[0].get(k) for k in ("race_id", "route_id", "timestamp_ms"))
    if (
        not all(isinstance(v, str) and v for v in context[:2])
        or type(context[2]) is not int
    ):
        raise ValueError("Expected identified race/route and integer timestamp")
    seen, groups = set(), defaultdict(list)
    for row in records:
        if (
            tuple(row.get(k) for k in ("race_id", "route_id", "timestamp_ms"))
            != context
        ):
            raise ValueError("Expected one race, route and exact timestamp")
        boat = row.get("competitor_id")
        if not isinstance(boat, str) or not boat or boat in seen:
            raise ValueError("Expected one observation per competitor across all legs")
        seen.add(boat)
        if row.get("leg_status") == "assigned":
            if type(row.get("leg_index")) is not int or row["leg_index"] < 0:
                raise ValueError("Assigned leg_index must be a nonnegative integer")
            groups[row["leg_index"]].append(row)
    scope, timestamp = [comparison_group, *context[:2]], context[2]
    previous = deepcopy(previous_state)
    if previous is not None and (
        not isinstance(previous, dict)
        or previous.get("scope") != scope
        or previous.get("reference_upwind_leg") != reference_upwind_leg
        or type(previous.get("timestamp_ms")) is not int
        or previous["timestamp_ms"] >= timestamp
    ):
        raise ValueError(
            "Expected earlier state from the same fleet/race/route and seed"
        )
    prior_wind = previous.get("wind") if previous else None
    prior_direction = prior_wind["wind_from_deg"] if prior_wind else None
    leg_states = previous["upwind_states"] if previous else {}
    prepared, geometries, candidates = {}, {}, []
    for index, group in sorted(groups.items()):
        group = sorted(group, key=lambda r: r["competitor_id"])
        groups[index] = group
        checked = rank_leg_snapshot(
            group, comparison_group=comparison_group, leg_type="upwind"
        )
        prepared[index] = checked
        reference = next(
            (r for r in checked if r["rank_status"] == "missing_wind"), None
        )
        geometry = (
            (
                reference["geometry_origin_points"],
                reference["geometry_destination_points"],
            )
            if reference
            else (None, None)
        )
        geometries[index] = geometry
        before = classify_leg_geometry(
            *geometry, wind_from_deg=prior_direction, **limits
        )
        eligible = (
            index == reference_upwind_leg
            if prior_direction is None
            else before["leg_type"] == "upwind"
        )
        if not eligible:
            continue
        result = rank_upwind_snapshot(
            group,
            comparison_group=comparison_group,
            previous_wind_state=leg_states.get(str(index)),
        )
        estimate = result["wind"]
        leg_states[str(index)] = estimate["state"]
        if (
            estimate["wind_from_deg"] is not None
            and estimate["source"] != "held_previous"
        ):
            candidates.append((index, estimate))
    if candidates:
        priority = {
            "estimated_tack_bisector": 0,
            "single_tack_offset": 1,
            "course_axis": 2,
        }
        index, wind = min(
            candidates,
            key=lambda p: (priority[p[1]["source"]], -p[1]["used_boats"], p[0]),
        )
        wind = {
            **wind,
            "reference_leg_index": index,
            "reference_timestamp_ms": timestamp,
        }
    elif prior_direction is not None:
        wind = deepcopy(prior_wind)
        wind.update(
            source="held_previous",
            status="held",
            method="carried_fleet_wind",
            used_boats=0,
            wind_age_s=(timestamp - wind["reference_timestamp_ms"]) / 1000,
            calibration_age_s=None
            if wind["state"]["calibration"] is None
            else (timestamp - wind["state"]["calibration"]["timestamp_ms"]) / 1000,
        )
    else:
        wind = dict(
            source="unavailable",
            status="missing_upwind_reference",
            wind_from_deg=None,
            reference_leg_index=None,
            reference_timestamp_ms=None,
            wind_age_s=None,
            used_boats=0,
        )
    wind["evaluated_timestamp_ms"] = timestamp
    wind["candidate_legs"] = [i for i, _ in candidates]
    wind_reference = dict(
        leg_type_wind_source=wind["source"],
        leg_type_wind_reference_leg=wind["reference_leg_index"],
        leg_type_wind_timestamp_ms=wind["reference_timestamp_ms"],
        leg_type_wind_age_s=wind["wind_age_s"],
    )
    by_boat, classifications = {}, []
    for index, group in sorted(groups.items()):
        classification = classify_leg_geometry(
            *geometries[index], wind_from_deg=wind["wind_from_deg"], **limits
        )
        classifications.append({"leg_index": index, **classification, **wind_reference})
        kind = classification["leg_type"]
        if kind is not None:
            ranked = rank_leg_snapshot(
                group,
                comparison_group=comparison_group,
                leg_type=kind,
                wind_from_deg=wind["wind_from_deg"] if kind == "upwind" else None,
            )
        else:
            ranked = prepared[index]
            for row in ranked:
                row["rank_method"] = None
                if row["rank_status"] == "missing_wind":
                    row["rank_status"] = "unclassified_leg"
        for row in ranked:
            by_boat[row["competitor_id"]] = {**row, **classification, **wind_reference}
    output = []
    for row in records:
        if row["competitor_id"] in by_boat:
            output.append(by_boat[row["competitor_id"]])
        else:
            output.append(
                {
                    **row,
                    **wind_reference,
                    "leg_type": None,
                    "leg_type_status": "unassigned_leg",
                    "leg_rank": None,
                    "rank_status": "unassigned_leg",
                    "rank_method": None,
                    "rank_score_m": None,
                    "rank_gap_to_leader_m": None,
                    "rank_gap_to_next_ahead_m": None,
                    "rank_wind_from_deg": None,
                    "rank_comparison_group": comparison_group,
                    "rank_snapshot_boats": 0,
                    "rank_compared_boats": 0,
                }
            )
    state = {
        "scope": scope,
        "timestamp_ms": timestamp,
        "reference_upwind_leg": reference_upwind_leg,
        "upwind_states": leg_states,
        "wind": wind,
    }
    return {"wind": wind, "legs": classifications, "rows": output, "state": state}
