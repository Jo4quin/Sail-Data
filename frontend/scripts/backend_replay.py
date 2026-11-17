"""Project current backend results into the replay; never recompute tactical scores."""

from collections import Counter, defaultdict
from itertools import groupby

from export_silver import coordinates, project

from sail_data.fleet_ranking import rank_fleet_snapshot
from sail_data.relative_gain import relative_gain_between_snapshots

VERSION = "backend-fleet-30s-v1"
HORIZON_MS = 30000
DISPLAY_MS = 5000


def gain_at_end(start, end, *, comparison_group, fleet_size):
    """Publish trailing 30 s gains at the END, retaining the initial reference.

    No subtraction of ranks across different populations or legs. Missing peers
    keep the backend's unavailable result. Each leg uses its initial type/wind.
    """
    initial, final = defaultdict(list), defaultdict(list)
    for row in start:
        if row.get("leg_status") == "assigned":
            initial[row["leg_index"]].append(row)
    for row in end:
        if row.get("leg_status") == "assigned":
            final[row["leg_index"]].append(row)
    gains = {}
    for index, rows in initial.items():
        reference = next((r for r in rows if r.get("leg_type") is not None), None)
        if reference is None or not final[index]:
            continue
        kind = reference["leg_type"]
        labels = relative_gain_between_snapshots(
            rows,
            final[index],
            comparison_group=comparison_group,
            fleet_size=fleet_size,
            leg_type=kind,
            wind_from_deg=reference.get("rank_wind_from_deg")
            if kind == "upwind"
            else None,
        )
        final_ids = {r["competitor_id"] for r in final[index]}
        for label in labels:
            if label["competitor_id"] in final_ids:
                gains[label["competitor_id"]] = label
    return gains


def build_replay(
    records,
    *,
    boats,
    route,
    comparison_group,
    reference_upwind_leg,
    evidence=None,
    display_seconds=5,
):
    """Update wind every second; export common 5 s display frames after scoring."""
    if display_seconds not in (5, 10, 15, 30):
        raise ValueError("display_seconds must divide the 30 s gain horizon")
    display_ms = display_seconds * 1000
    records = sorted(records, key=lambda r: (r["timestamp_ms"], r["competitor_id"]))
    if not records:
        raise ValueError("No hay observaciones preparadas")
    fleet = {r["competitor_id"]: r for r in boats}
    if (
        len(fleet) != len(boats)
        or not {r["competitor_id"] for r in records} <= fleet.keys()
    ):
        raise ValueError("La flota debe identificar todos los barcos sin duplicados")
    origin = next((coordinates(r) for r in records if coordinates(r)), None)
    if origin is None:
        raise ValueError("No hay coordenadas válidas")
    start_ms = records[0]["timestamp_ms"]
    state, history = None, {}
    points, controls = defaultdict(list), {}
    wind_frames, counts = [], Counter()
    route_by_sequence = {int(r["sequence"]): r for r in route}
    for timestamp, snapshot in groupby(records, key=lambda r: r["timestamp_ms"]):
        result = rank_fleet_snapshot(
            snapshot,
            comparison_group=comparison_group,
            reference_upwind_leg=reference_upwind_leg,
            previous_state=state,
        )
        state = result["state"]
        wind = result["wind"]
        counts["wind:" + wind["source"]] += 1
        if (timestamp - start_ms) % display_ms:
            continue
        rows = result["rows"]
        gains = gain_at_end(
            history.get(timestamp - HORIZON_MS, []),
            rows,
            comparison_group=comparison_group,
            fleet_size=len(fleet),
        )
        history[timestamp] = rows
        history = {t: r for t, r in history.items() if t >= timestamp - HORIZON_MS}
        elapsed = (timestamp - start_ms) / 1000
        wind_frames.append(
            dict(
                t=elapsed,
                fromDeg=wind["ins_wind_from_deg"],
                avgFromDeg=wind["avg_wind_from_deg"],
                source=wind["source"],
                boatCount=wind["used_boats"],
                ageS=wind["wind_age_s"],
                referenceLeg=wind["reference_leg_index"],
                avgStatus=wind["avg_wind_status"],
            )
        )
        if evidence:
            evidence(
                dict(
                    timestamp_ms=timestamp,
                    wind=wind,
                    legs=result["legs"],
                    rows=rows,
                    gains=list(gains.values()),
                )
            )
        for row in rows:
            coords = coordinates(row)
            if coords is None:
                continue
            boat = row["competitor_id"]
            x, y = project(*coords, origin)
            label = gains.get(boat)
            status = label["relative_gain_status"] if label else "no_same_leg_window"
            counts["gain:" + status] += 1
            counts["rank:" + row["rank_status"]] += 1
            previous = points[boat][-1] if points[boat] else None
            points[boat].append(
                dict(
                    t=elapsed,
                    timestampMs=timestamp,
                    x=x,
                    y=y,
                    speedKnots=row.get("gps_speed_knots"),
                    courseDeg=row.get("gps_course_deg"),
                    leg=row.get("leg_index")
                    if row["leg_status"] == "assigned"
                    else None,
                    legType=row.get("leg_type"),
                    legRank=row.get("leg_rank"),
                    rankComparedBoats=row.get("rank_compared_boats"),
                    rankStatus=row["rank_status"],
                    rankMethod=row.get("rank_method"),
                    gapToLeaderM=row.get("rank_gap_to_leader_m"),
                    gainM=label["relative_gain_m"] if label else None,
                    positionsGained=label["positions_gained_in_cohort"]
                    if label
                    else None,
                    gainPeers=len(label["relative_gain_neighbor_ids"])
                    if label
                    else None,
                    gainStatus=status,
                    gainAt=elapsed if label else None,
                    gainStartMs=label["relative_gain_start_ms"] if label else None,
                    gainEndMs=label["relative_gain_end_ms"] if label else None,
                    quality=row.get("sync_position_status"),
                    speedQuality="derived_gps",
                    sourceRecord=row.get("source_record"),
                    syncSourceRecords=row.get("sync_source_records", []),
                    segmentId=row.get("segment_id"),
                    breakBefore=bool(
                        previous
                        and (
                            elapsed - previous["t"] > display_seconds
                            or row.get("segment_id") != previous["segmentId"]
                            or row.get("leg_index") != previous["leg"]
                        )
                    ),
                )
            )
        # Draw the effective geometry used for the current ranking, including
        # the fixed start and accepted point-mark estimates. No legacy tracker join.
        current_controls = {}
        for row in rows:
            if row.get("geometry_status") != "available":
                continue
            for side, sequence in (
                ("origin", row["leg_index"]),
                ("destination", row["leg_index"] + 1),
            ):
                key = "geometry_" + side + "_"
                geometry = row[key + "points"]
                if (
                    sequence in current_controls
                    and current_controls[sequence] != geometry
                ):
                    raise ValueError(
                        "Geometrías efectivas incompatibles para un control"
                    )
                if sequence in current_controls:
                    continue
                current_controls[sequence] = geometry
                meta = route_by_sequence[sequence]
                control = controls.setdefault(
                    sequence,
                    dict(
                        id=f"{meta['control_id']}:{sequence}",
                        label=meta.get("control_short_name", str(sequence)),
                        type="start"
                        if sequence == 0
                        else "finish"
                        if sequence == max(route_by_sequence)
                        else "mark",
                        positions=[],
                    ),
                )
                endpoints = [
                    dict(zip(("x", "y"), project(*p, origin))) for p in geometry
                ]
                control["positions"].append(
                    dict(
                        t=elapsed,
                        x=sum(p["x"] for p in endpoints) / len(endpoints),
                        y=sum(p["y"] for p in endpoints) / len(endpoints),
                        endpoints=endpoints,
                        geometrySource=row.get(key + "source"),
                        sourceRecords=row.get(key + "source_records", []),
                    )
                )
    output = [
        dict(
            id=boat,
            name=(fleet[boat].get("competitor_entry") or boat).strip(),
            sail=(fleet[boat].get("boat_short_name") or "").strip(),
            points=track,
        )
        for boat, track in points.items()
    ]
    output.sort(key=lambda b: (-len(b["points"]), b["id"]))
    counts["exported_points"] = sum(len(b["points"]) for b in output)
    counts["declared_fleet_boats"] = len(fleet)
    counts["displayed_boats"] = len(output)
    counts["boats_without_display_positions"] = len(fleet) - len(output)
    return (
        dict(
            boats=output,
            controls=[controls[i] for i in sorted(controls)],
            backendWind=wind_frames,
            marks=[],
            wind=None,
            windEstimates=[],
            origin=dict(latitude=origin[0], longitude=origin[1]),
            analysis=dict(
                version=VERSION,
                gainHorizonSeconds=30,
                description="Puestos por pierna y ganancia en 30 s frente a rivales fijos; viento INS para puestos y AVG para tipos.",
            ),
        ),
        start_ms,
        dict(counts),
    )
