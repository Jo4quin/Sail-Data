"""Past-only pilot features; original domain modules remain unchanged."""

import math
from bisect import bisect_right
from collections import defaultdict
from statistics import mean, median, pstdev

from sail_data.course_geometry import (
    _control_at,
    build_control_tracks,
    resolve_control_identities,
)
from sail_data.gps import distance_and_bearing
from sail_data.wind import update_upwind_wind

STEP_MS = HORIZON_MS = 30000
MAX_AGE_MS = MAX_INTERVAL_MS = 10000
MAX_SPEED_MPS = 15.0  # Pilot input eligibility, not a change to GPS cleaning.
BASE_FEATURES = (
    "speed_mps",
    "mean_speed_30s",
    "std_speed_30s",
    "speed_change_30s",
    "turn_sin_30s",
    "turn_cos_30s",
    "gps_age_s",
    "gps_interval_s",
    "relative_fleet_speed_mps",
    "fleet_coverage",
    "progress_initial_axis",
    "lateral_initial_axis",
)
WIND_FEATURES = (
    "heading_wind_sin",
    "heading_wind_cos",
    "relative_fleet_vmg_mps",
    "wind_calibrated",
    "wind_support_fraction",
)


def first_axis(controls, route, race_id, start_ms):
    """Only reported marks available at the declared start; no estimated marks."""
    resolved, _ = resolve_control_identities(controls, route)
    tracks = build_control_tracks(resolved, race_id)["tracks"]
    ordered = {int(r["sequence"]): r for r in route}
    marks = [_control_at(ordered[i], start_ms, tracks, MAX_AGE_MS) for i in (0, 1)]
    if any(m["status"] != "available" for m in marks):
        raise ValueError("initial_controls_unavailable")
    centers = [tuple(mean(p[i] for p in m["points"]) for i in (0, 1)) for m in marks]
    length, axis = distance_and_bearing(*centers)
    if axis is None or length <= 0:
        raise ValueError("initial_axis_unavailable")
    return dict(
        origin=centers[0],
        length_m=length,
        bearing_deg=axis,
        source_records=[r for m in marks for r in m["refs"]],
        available_at_ms=start_ms,
    )


def index_raw(rows, boats):
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["competitor_id"] not in boats:
            continue
        try:
            t = int(row["timestamp_unix_ms"])
            p = float(row["latitude"]), float(row["longitude"])
            if not all(math.isfinite(v) for v in p) or not (
                -90 <= p[0] <= 90 and -180 <= p[1] <= 180
            ):
                p = None
        except (ValueError, TypeError):
            continue
        grouped[row["competitor_id"]][t].append((p, row["source_record"]))
    indexed = {}
    for boat, by_time in grouped.items():
        observations = []
        for t, values in sorted(by_time.items()):
            positions = {p for p, _ in values}
            point = next(iter(positions)) if len(positions) == 1 else None
            observations.append((t, point, [r for _, r in values]))
        indexed[boat] = ([r[0] for r in observations], observations)
    return indexed


def index_passings(rows):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["competitor_id"]].append(
            (int(r["timestamp_unix_ms"]), int(r["sequence"]))
        )
    return {
        boat: (sorted({t for t, _ in values}), sorted(values))
        for boat, values in grouped.items()
    }


def on_first_leg(passings, boat, timestamp):
    # A future arrival at the first mark is never required to identify this leg.
    times, values = passings.get(boat, ([], []))
    if not times or bisect_right(times, timestamp) == 0:
        return False
    past = [sequence for t, sequence in values if t <= timestamp]
    return bool(past) and max(past) == 0


def boat_motion(track, timestamp):
    times, observations = track
    end = bisect_right(times, timestamp)
    start = max(0, bisect_right(times, timestamp - HORIZON_MS) - 1)
    window = observations[start:end]
    if (
        len(window) < 3
        or timestamp - window[-1][0] > MAX_AGE_MS
        or window[-1][0] - window[0][0] < 20000
    ):
        return None
    speeds, headings, intervals = [], [], []
    for a, b in zip(window, window[1:]):
        dt = b[0] - a[0]
        if a[1] is None or b[1] is None or not 0 < dt <= MAX_INTERVAL_MS:
            return None
        distance, bearing = distance_and_bearing(a[1], b[1])
        speed = distance / (dt / 1000)
        if bearing is None or speed > MAX_SPEED_MPS:
            return None
        speeds.append(speed)
        headings.append(bearing)
        intervals.append(dt / 1000)
    turn = math.radians((headings[-1] - headings[0] + 180) % 360 - 180)
    return dict(
        speed_mps=speeds[-1],
        mean_speed_30s=mean(speeds),
        std_speed_30s=pstdev(speeds),
        speed_change_30s=speeds[-1] - speeds[0],
        turn_sin_30s=math.sin(turn),
        turn_cos_30s=math.cos(turn),
        gps_age_s=(timestamp - window[-1][0]) / 1000,
        gps_interval_s=intervals[-1],
        heading=headings[-1],
        point=window[-1][1],
        raw_source_records=[ref for _, _, refs in window for ref in refs],
        available_at_ms=window[-1][0],
    )


def feature_frames(
    raw, passings, *, boats, race_id, route_id, axis, start_ms, end_ms, anchor_ms
):
    """Independent 30 s schedule, before joining labels. No session metric is read."""
    tracks, passages = index_raw(raw, boats), index_passings(passings)
    first = anchor_ms + math.ceil((start_ms - anchor_ms) / STEP_MS) * STEP_MS
    state = None
    for t in range(first, end_ms + 1, STEP_MS):
        motions = {
            b: boat_motion(track, t)
            for b, track in tracks.items()
            if on_first_leg(passages, b, t)
        }
        motions = {b: m for b, m in motions.items() if m is not None}
        if not motions:
            continue
        snapshot = [
            dict(
                race_id=race_id,
                route_id=route_id,
                leg_index=0,
                leg_status="assigned",
                competitor_id=b,
                timestamp_ms=t,
                gps_course_deg=m["heading"],
                gps_speed_mps=m["speed_mps"],
                interval_usable=True,
                gps_uses_reconstructed_positions=False,
            )
            for b, m in sorted(motions.items())
        ]
        wind = update_upwind_wind(
            snapshot,
            comparison_group=race_id,
            upwind_axis_deg=axis["bearing_deg"],
            previous_state=state,
        )
        state = wind["state"]
        angle = wind["wind_from_deg"]
        fleet_speed = median(m["speed_mps"] for m in motions.values())
        vmg = {
            b: m["speed_mps"] * math.cos(math.radians(m["heading"] - angle))
            for b, m in motions.items()
        }
        fleet_vmg = median(vmg.values())
        for b, m in sorted(motions.items()):
            distance, bearing = distance_and_bearing(axis["origin"], m["point"])
            offset = math.radians(
                (bearing if bearing is not None else axis["bearing_deg"])
                - axis["bearing_deg"]
            )
            relative = math.radians(m["heading"] - angle)
            features = {k: m[k] for k in BASE_FEATURES[:8]}
            features.update(
                relative_fleet_speed_mps=m["speed_mps"] - fleet_speed,
                fleet_coverage=len(motions) / len(boats),
                progress_initial_axis=distance * math.cos(offset) / axis["length_m"],
                lateral_initial_axis=distance * math.sin(offset) / axis["length_m"],
                heading_wind_sin=math.sin(relative),
                heading_wind_cos=math.cos(relative),
                relative_fleet_vmg_mps=vmg[b] - fleet_vmg,
                wind_calibrated=float(state["calibration"] is not None),
                wind_support_fraction=wind["used_boats"] / len(boats),
            )
            yield dict(
                race_id=race_id,
                boat_id=b,
                decision_ms=t,
                features=features,
                feature_available_at_ms=max(
                    axis["available_at_ms"],
                    *(m["available_at_ms"] for m in motions.values()),
                ),
                raw_source_records=m["raw_source_records"],
                wind_source=wind["source"],
            )
