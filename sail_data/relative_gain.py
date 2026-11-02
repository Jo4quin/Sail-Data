"""Retrospective labels from two snapshots, with a fixed cohort and reference."""

import math
from decimal import Decimal
from statistics import median

from sail_data.ranking import rank_leg_snapshot


def neighbor_count_for_fleet(fleet_size, *, neighbor_fraction=0.2, min_neighbors=8):
    """Choose N from race-fleet membership, never snapshot GPS availability."""
    if type(fleet_size) is not int or fleet_size < 1:
        raise ValueError("fleet_size must be a positive integer")
    if type(min_neighbors) is not int or min_neighbors < 1:
        raise ValueError("min_neighbors must be a positive integer")
    if (
        type(neighbor_fraction) not in (int, float)
        or not math.isfinite(neighbor_fraction)
        or not 0 < neighbor_fraction <= 1
    ):
        raise ValueError("neighbor_fraction must be numeric and in (0, 1]")
    rivals = fleet_size - 1
    proportional = math.ceil(Decimal(str(neighbor_fraction)) * rivals)
    return min(rivals, max(min_neighbors, proportional))


def relative_gain_between_snapshots(
    start_records,
    end_records,
    *,
    comparison_group,
    leg_type,
    fleet_size,
    neighbor_fraction=0.2,
    min_neighbors=8,
    wind_from_deg=None,
):
    """Return initial rows with relative-gain labels and per-rival evidence.

    Inputs are nonempty, exact-time snapshots of the same fleet/race/route/leg.
    Select nearest rivals by initial score only, including ties at the cutoff.
    Keep initial controls and wind for both measurements. Require every chosen
    rival at the end; never replace missing rivals or silently shrink the cohort.
    Wind for upwind must be supplied from the initial instant (e.g. its estimate).
    fleet_size is the declared number of participants in this race's fleet;
    do not obtain it from the number of rows in either snapshot.
    """
    neighbor_count = neighbor_count_for_fleet(
        fleet_size, neighbor_fraction=neighbor_fraction, min_neighbors=min_neighbors
    )
    start_records, end_records = list(start_records), list(end_records)
    if not start_records or not end_records:
        raise ValueError("Both snapshots must be nonempty")
    options = dict(
        comparison_group=comparison_group,
        leg_type=leg_type,
        wind_from_deg=wind_from_deg,
    )
    start = rank_leg_snapshot(start_records, **options)
    end = rank_leg_snapshot(end_records, **options)
    if len({r["competitor_id"] for r in start + end}) > fleet_size:
        raise ValueError("Observed competitors exceed declared fleet_size")
    context_fields = ("race_id", "route_id", "leg_index")
    if any(start[0][k] != end[0][k] for k in context_fields):
        raise ValueError("Snapshots must share race, route and leg")
    start_ms, end_ms = start[0]["timestamp_ms"], end[0]["timestamp_ms"]
    if end_ms <= start_ms:
        raise ValueError("End timestamp must be later than start timestamp")

    valid_start = [r for r in start if r["rank_status"] == "ranked"]
    reference = None
    if valid_start:
        first = valid_start[0]
        reference = {
            "policy": "fixed_start_controls_and_wind",
            "timestamp_ms": start_ms,
            "wind_from_deg": first["rank_wind_from_deg"],
            "rank_method": first["rank_method"],
            "controls": {k: v for k, v in first.items() if k.startswith("geometry_")},
        }
        # Eligibility is checked against the original end snapshot first. Only
        # usable rows are rescored in the initial frame; source rows stay intact.
        rescored = {
            r["competitor_id"]: r
            for r in rank_leg_snapshot(
                [
                    {**r, **reference["controls"]}
                    for r in end
                    if r["rank_status"] == "ranked"
                ],
                **options,
            )
        }
        end = [rescored.get(r["competitor_id"], r) for r in end]
    end_by_boat = {r["competitor_id"]: r for r in end}
    output = []
    for initial in start:
        boat = initial["competitor_id"]
        row = {
            **initial,
            "relative_gain_m": None,
            "positions_gained_in_cohort": None,
            "relative_gain_status": "unavailable_start",
            "relative_gain_start_ms": start_ms,
            "relative_gain_end_ms": end_ms,
            "relative_gain_horizon_ms": end_ms - start_ms,
            "relative_gain_requested_neighbors": neighbor_count,
            "relative_gain_fleet_size": fleet_size,
            "relative_gain_neighbor_fraction": neighbor_fraction,
            "relative_gain_min_neighbors": min_neighbors,
            "relative_gain_neighbor_ids": [],
            "relative_gain_reference": reference,
            "relative_gain_comparisons": [],
            "relative_gain_unavailable": [],
            "relative_gain_end_source_record": None,
        }
        output.append(row)
        if initial["rank_status"] != "ranked":
            row["relative_gain_unavailable"] = [
                dict(competitor_id=boat, reason=initial["rank_status"], at="start")
            ]
            continue
        score = initial["rank_score_m"]
        candidates = sorted(
            (abs(r["rank_score_m"] - score), r["competitor_id"], r)
            for r in valid_start
            if r["competitor_id"] != boat
        )
        if neighbor_count == 0 or len(candidates) < neighbor_count:
            row["relative_gain_status"] = "insufficient_start_neighbors"
            continue
        cutoff = candidates[neighbor_count - 1][0]
        peers = [r for distance, _, r in candidates if distance <= cutoff]
        row["relative_gain_neighbor_ids"] = [r["competitor_id"] for r in peers]
        for member in [initial, *peers]:
            member_id = member["competitor_id"]
            final = end_by_boat.get(member_id)
            if final is None or final["rank_status"] != "ranked":
                row["relative_gain_unavailable"].append(
                    dict(
                        competitor_id=member_id,
                        reason="missing_observation"
                        if final is None
                        else final["rank_status"],
                        at="end",
                    )
                )
        if row["relative_gain_unavailable"]:
            row["relative_gain_status"] = "incomplete_end_cohort"
            continue
        final = end_by_boat[boat]
        row["relative_gain_end_source_record"] = final.get("source_record")
        ahead_start = ahead_end = 0
        for peer in peers:
            peer_end = end_by_boat[peer["competitor_id"]]
            separation_start = score - peer["rank_score_m"]
            separation_end = final["rank_score_m"] - peer_end["rank_score_m"]
            ahead_start += separation_start < 0
            ahead_end += separation_end < 0
            row["relative_gain_comparisons"].append(
                dict(
                    competitor_id=peer["competitor_id"],
                    start_source_record=peer.get("source_record"),
                    end_source_record=peer_end.get("source_record"),
                    relative_position_start_m=separation_start,
                    relative_position_end_m=separation_end,
                    gain_m=separation_end - separation_start,
                )
            )
        row.update(
            relative_gain_m=median(
                p["gain_m"] for p in row["relative_gain_comparisons"]
            ),
            positions_gained_in_cohort=ahead_start - ahead_end,
            relative_gain_status="computed",
        )
    return output
