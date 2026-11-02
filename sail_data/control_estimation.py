"""Retrospective passage references, dispersion checks and selection policy."""

import math
from bisect import bisect_left
from collections import Counter, defaultdict
from statistics import median

from sail_data.gps import distance_and_bearing


def _sample_at(rows, times, timestamp, max_gap_ms):
    index = bisect_left(times, timestamp)
    if index < len(times) and times[index] == timestamp:
        anchors = [rows[index]]
    elif 0 < index < len(times) and times[index] - times[index - 1] <= max_gap_ms:
        anchors = rows[index - 1 : index + 1]
    else:
        return None, []
    points = []
    for row in anchors:
        lat, lon = row["latitude_clean"], row["longitude_clean"]
        if (
            lat is None
            or lon is None
            or not math.isfinite(lat)
            or not math.isfinite(lon)
        ):
            return None, []
        if not -90 <= lat <= 90 or not -180 <= lon <= 180:
            return None, []
        points.append((lat, lon))
    refs = [row["source_record"] for row in anchors]
    if len(points) == 1:
        return points[0], refs
    fraction = (timestamp - anchors[0]["timestamp_ms"]) / (
        anchors[1]["timestamp_ms"] - anchors[0]["timestamp_ms"]
    )
    lat = points[0][0] + fraction * (points[1][0] - points[0][0])
    delta_lon = (points[1][1] - points[0][1] + 180) % 360 - 180
    lon = (points[0][1] + fraction * delta_lon + 180) % 360 - 180
    return (lat, lon), refs


def sample_control_passages(
    records, route, passings, *, max_gap_ms=10000, turn_window_ms=15000
):
    """Sample each boat at recorded control passages and measure surrounding turn.

    Prepared coordinates must be numeric and retain source_record. Interpolation
    only locates a passage between anchors <= max_gap_ms apart; it does not alter
    telemetry. No extrapolation. A turn alone never identifies a mark.
    """
    if max_gap_ms <= 0 or turn_window_ms <= 0:
        raise ValueError("Sampling windows must be positive")
    route = list(route)
    if len({(r["race_id"], r["route_id"]) for r in route}) != 1:
        raise ValueError("Expected one race/route")
    race_id, route_id = route[0]["race_id"], route[0]["route_id"]
    controls = {int(r["sequence"]): r for r in route}
    if len(controls) != len(route):
        raise ValueError("Duplicate route sequence")
    boats = defaultdict(list)
    for row in records:
        if row["race_id"] != race_id:
            raise ValueError("Telemetry belongs to another race")
        boats[row["competitor_id"]].append(row)
    times = {}
    for boat, rows in boats.items():
        rows.sort(key=lambda row: row["timestamp_ms"])
        times[boat] = [row["timestamp_ms"] for row in rows]
        if len(set(times[boat])) != len(rows):
            raise ValueError("Duplicate telemetry timestamps")
    passings = list(passings)
    keys = Counter((r["competitor_id"], r["sequence"]) for r in passings)
    output = []
    for passing in passings:
        if passing["race_id"] != race_id:
            raise ValueError("Passing belongs to another race")
        boat, sequence = passing["competitor_id"], int(passing["sequence"])
        timestamp = int(passing["timestamp_unix_ms"])
        control = controls.get(sequence)
        if control is None or control["control_id"] != passing["control_id"]:
            raise ValueError("Passing does not match route sequence")
        row = dict(
            race_id=race_id,
            route_id=route_id,
            competitor_id=boat,
            sequence=sequence,
            control_id=control["control_id"],
            control_kind="point"
            if len(control["positioned_item_ids"].split("|")) == 1
            else "line_or_gate",
            passing_timestamp_ms=timestamp,
            passing_source_record=passing["source_record"],
            sample_status="missing_position",
            latitude=None,
            longitude=None,
            telemetry_source_records=[],
            turn_source_records=[],
            turn_deg=None,
            estimation_mode="retrospective",
        )
        output.append(row)
        if keys[(boat, passing["sequence"])] != 1:
            row["sample_status"] = "ambiguous_passing"
            continue
        track, ts = boats[boat], times.get(boat, [])
        point, refs = _sample_at(track, ts, timestamp, max_gap_ms)
        if point is None:
            continue
        row.update(
            sample_status="available",
            latitude=point[0],
            longitude=point[1],
            telemetry_source_records=refs,
        )
        before, before_refs = _sample_at(
            track, ts, timestamp - turn_window_ms, max_gap_ms
        )
        after, after_refs = _sample_at(
            track, ts, timestamp + turn_window_ms, max_gap_ms
        )
        if before is not None and after is not None:
            _, incoming = distance_and_bearing(before, point)
            _, outgoing = distance_and_bearing(point, after)
            if incoming is not None and outgoing is not None:
                row["turn_deg"] = (outgoing - incoming + 180) % 360 - 180
                row["turn_source_records"] = sorted(
                    set(before_refs + refs + after_refs)
                )
    return output


def estimate_control_references(samples, *, min_boats=5):
    """Robust centers of observed passages, with spread and held-out boat checks.

    A candidate approximates a passage area, not the exact buoy or gate endpoints.
    Qualification is separate from estimation; per-sequence groups keep repeated
    visits separate. P90 radii describe samples, not confidence levels.
    """
    if type(min_boats) is not int or min_boats < 3:
        raise ValueError("min_boats must be at least three")
    groups = defaultdict(list)
    for row in samples:
        groups[
            (row["race_id"], row["route_id"], row["sequence"], row["control_id"])
        ].append(row)
    output = []
    for (race, route, sequence, control), group in sorted(groups.items()):
        valid = sorted(
            (r for r in group if r["sample_status"] == "available"),
            key=lambda r: r["competitor_id"],
        )
        if len({r["competitor_id"] for r in valid}) != len(valid):
            raise ValueError("Expected at most one passage per boat/sequence")
        result = dict(
            race_id=race,
            route_id=route,
            sequence=sequence,
            control_id=control,
            control_kind=group[0]["control_kind"],
            status="insufficient_boats",
            boats=len(valid),
            latitude=None,
            longitude=None,
            median_radius_m=None,
            p90_radius_m=None,
            held_out_median_m=None,
            held_out_p90_m=None,
            temporal_center_shift_m=None,
            median_abs_turn_deg=None,
            turns_available=0,
            first_passing_ms=None,
            last_passing_ms=None,
            passing_source_records=[r["passing_source_record"] for r in valid],
            telemetry_source_records=sorted(
                {ref for r in valid for ref in r["telemetry_source_records"]}
            ),
            estimation_mode="retrospective_passage_area",
        )
        output.append(result)
        if len(valid) < min_boats:
            continue
        origin_lon = valid[0]["longitude"]
        points = [
            (
                r["latitude"],
                origin_lon + (r["longitude"] - origin_lon + 180) % 360 - 180,
            )
            for r in valid
        ]
        center = (median(p[0] for p in points), median(p[1] for p in points))
        distances = sorted(distance_and_bearing(center, p)[0] for p in points)
        training, held_out = points[::2], points[1::2]
        training_center = (
            median(p[0] for p in training),
            median(p[1] for p in training),
        )
        held_distances = sorted(
            distance_and_bearing(training_center, p)[0] for p in held_out
        )
        turns = [abs(r["turn_deg"]) for r in valid if r["turn_deg"] is not None]
        chronological = sorted(valid, key=lambda r: r["passing_timestamp_ms"])
        half = len(chronological) // 2
        centers = []
        for subset in (chronological[:half], chronological[-half:]):
            centers.append(
                (
                    median(r["latitude"] for r in subset),
                    median(
                        origin_lon + (r["longitude"] - origin_lon + 180) % 360 - 180
                        for r in subset
                    ),
                )
            )
        result.update(
            status="candidate_for_review",
            latitude=center[0],
            longitude=(center[1] + 180) % 360 - 180,
            median_radius_m=median(distances),
            p90_radius_m=distances[math.ceil(0.9 * len(distances)) - 1],
            held_out_median_m=median(held_distances),
            held_out_p90_m=held_distances[math.ceil(0.9 * len(held_distances)) - 1],
            temporal_center_shift_m=distance_and_bearing(*centers)[0],
            median_abs_turn_deg=median(turns) if turns else None,
            turns_available=len(turns),
            first_passing_ms=min(r["passing_timestamp_ms"] for r in valid),
            last_passing_ms=max(r["passing_timestamp_ms"] for r in valid),
        )
    return output


def qualify_control_references(estimates, *, max_radius_m=20.0):
    """Select point references for an explicit, experimental substitution policy.

    Both P90 radii and first/last-half center separation must be <= the limit.
    Replacement discrepancy is > max(limit, 3 * largest P90). This is a heuristic,
    not a confidence interval; a gate's passage cloud never supplies its endpoints.
    """
    if not math.isfinite(max_radius_m) or max_radius_m <= 0:
        raise ValueError("max_radius_m must be finite and positive")
    result, seen = [], set()
    for original in estimates:
        key = (original["race_id"], original["route_id"], original["sequence"])
        if key in seen:
            raise ValueError("Duplicate control reference sequence")
        seen.add(key)
        row = {
            **original,
            "reference_id": "/".join(map(str, key)),
            "selection_status": "ineligible",
            "replacement_distance_m": None,
        }
        if original["control_kind"] != "point":
            row["selection_status"] = "line_or_gate_preserved"
        elif original["status"] != "candidate_for_review" or original["boats"] < 5:
            row["selection_status"] = "insufficient_support"
        else:
            quality = [
                original.get(k)
                for k in ("p90_radius_m", "held_out_p90_m", "temporal_center_shift_m")
            ]
            lat, lon = original["latitude"], original["longitude"]
            if (
                any(v is None or not math.isfinite(v) or v < 0 for v in quality)
                or lat is None
                or lon is None
                or not math.isfinite(lat)
                or not math.isfinite(lon)
                or not -90 <= lat <= 90
                or not -180 <= lon <= 180
            ):
                row["selection_status"] = "invalid_reference"
            elif max(quality[:2]) > max_radius_m:
                row["selection_status"] = "dispersed_passages"
            elif quality[2] > max_radius_m:
                row["selection_status"] = "temporal_shift"
            else:
                row["selection_status"] = "eligible"
                row["replacement_distance_m"] = max(max_radius_m, 3 * max(quality[:2]))
        result.append(row)
    return result
