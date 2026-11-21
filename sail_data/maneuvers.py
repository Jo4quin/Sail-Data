"""Retrospective, reviewable GPS maneuvers and mark-speed evidence.

No maneuver is declared observed/confirmed by this detector. Source intervals,
wind provenance and missing-data statuses remain separate from human review.
"""

import math
from bisect import bisect_right
from collections import defaultdict
from statistics import mean

from sail_data.gps import distance_and_bearing
from sail_data.leg_summary import start_timestamp
from sail_data.legs import assign_legs

VERSION = "maneuvers-1"
STABLE_S = 5
TOLERANCE_DEG = 15
MAX_GAP_S = 10
KNOTS_PER_MPS = 3600 / 1852
MARK_WINDOW_MAX_S = 60


def delta(a, b):
    return (a - b + 180) % 360 - 180


def position(row):
    values = row.get("latitude_clean"), row.get("longitude_clean")
    if not all(type(v) in (float, int) and math.isfinite(v) for v in values):
        return None
    return values if abs(values[0]) <= 90 and abs(values[1]) <= 180 else None


class Track:
    """Adjacent clean intervals only; interpolate at most 10 s, never extrapolate."""

    def __init__(self, rows, origin_ms):
        rows = sorted(rows, key=lambda r: r["timestamp_ms"])
        self.intervals = []
        for a, b in zip(rows, rows[1:]):
            start = (a["timestamp_ms"] - origin_ms) / 1000
            end = (b["timestamp_ms"] - origin_ms) / 1000
            pa, pb = position(a), position(b)
            if not (0 < end - start <= MAX_GAP_S and pa and pb):
                continue
            if a.get("segment_id") is None or a.get("segment_id") != b.get(
                "segment_id"
            ):
                continue
            meters, heading = distance_and_bearing(pa, pb)
            self.intervals.append(
                dict(
                    start=start,
                    end=end,
                    a=pa,
                    b=pb,
                    speed=meters / (end - start) * KNOTS_PER_MPS,
                    heading=heading,
                    refs=[a.get("source_record"), b.get("source_record")],
                )
            )
        self.starts = [r["start"] for r in self.intervals]

    def at(self, t):
        i = bisect_right(self.starts, t) - 1
        if i < 0 or t > self.intervals[i]["end"]:
            return None
        return self.intervals[i]

    def xy(self, t):
        row = self.at(t)
        if row is None:
            return None
        f = (t - row["start"]) / (row["end"] - row["start"])
        return (
            row["a"][0] + f * (row["b"][0] - row["a"][0]),
            (row["a"][1] + f * delta(row["b"][1], row["a"][1]) + 180) % 360 - 180,
        )

    def window(self, start, end):
        if end <= start:
            return None
        total, covered, speeds, refs = 0.0, 0.0, [], set()
        i = max(0, bisect_right(self.starts, start) - 1)
        for index in range(i, len(self.intervals)):
            row = self.intervals[index]
            if row["start"] >= end:
                break
            dt = max(0, min(end, row["end"]) - max(start, row["start"]))
            if dt:
                covered += dt
                total += dt * row["speed"]
                speeds.append(row["speed"])
                refs.update(r for r in row["refs"] if r is not None)
        if covered < end - start - 1e-6:
            return None
        return dict(mean=total / covered, minimum=min(speeds), refs=sorted(refs))

    def stable(self, t):
        if self.window(t, t + STABLE_S) is None:
            return None
        headings = [
            self.at(t + n)["heading"] if self.at(t + n) else None
            for n in range(STABLE_S + 1)
        ]
        if any(v is None for v in headings):
            return None
        x = sum(math.cos(math.radians(v)) for v in headings)
        y = sum(math.sin(math.radians(v)) for v in headings)
        if math.hypot(x, y) < 1e-9:
            return None
        center = math.degrees(math.atan2(y, x)) % 360
        return (
            center
            if max(abs(delta(v, center)) for v in headings) <= TOLERANCE_DEG
            else None
        )


def classify_turn(headings, wind_from):
    if wind_from is None:
        return "unclassified"
    crossings = []
    angle = delta(headings[0], wind_from)
    for a, b in zip(headings, headings[1:]):
        following = angle + delta(b, a)
        low, high = sorted((angle, following))
        for boundary in range(math.floor(low / 180) + 1, math.floor(high / 180) + 1):
            crossings.append("tack" if boundary % 2 == 0 else "gybe")
        angle = following
    return (
        crossings[0]
        if len(crossings) == 1
        else "course_change"
        if not crossings
        else "unclassified"
    )


def detect_turns(track, start, end, leg_at, wind_at):
    result = []
    t = math.ceil(start) + STABLE_S
    while t + STABLE_S < end:
        before = track.stable(t - STABLE_S)
        next_row = track.at(t + 1)
        if (
            before is None
            or next_row is None
            or next_row["heading"] is None
            or abs(delta(next_row["heading"], before)) <= TOLERANCE_DEG
        ):
            t += 1
            continue
        finish = t + 1
        while finish + STABLE_S <= end:
            row = track.at(finish)
            if row is None or row["heading"] is None or leg_at(finish) is None:
                break
            after = track.stable(finish)
            if after is not None:
                # Two non-overlapping stability bands, rather than GPS wobble.
                if abs(delta(after, before)) > 2 * TOLERANCE_DEG:
                    wind = wind_at(t)
                    headings = (
                        [before]
                        + [track.at(n)["heading"] for n in range(t + 1, finish + 1)]
                        + [after]
                    )
                    result.append(
                        dict(
                            start=t,
                            end=finish,
                            leg=leg_at(t),
                            type=classify_turn(headings, wind["fromDeg"]),
                            wind=wind,
                        )
                    )
                break
            finish += 1
        t = max(t + 1, finish + STABLE_S)
    return result


def execution(track, event, next_start, crossed):
    start, end = event["start"], event["end"]
    entry = track.window(start - 10, start) if start - 10 >= crossed else None
    turn = track.window(start, end)
    exit_speed = track.window(end, end + STABLE_S)
    recovery, status = None, "insufficient_data"
    if entry and entry["mean"] > 0 and turn:
        status = "not_recovered"
        for t in range(math.ceil(end), math.floor(next_start - 3) + 1):
            hold = track.window(t, t + 3)
            if hold is None:
                status = "insufficient_data"
                break
            if hold["minimum"] >= entry["mean"] * 0.95:
                recovery = t
                status = "recovered"
                break
    return dict(
        entryKnots=entry["mean"] if entry else None,
        minimumKnots=turn["minimum"] if turn else None,
        exitKnots=exit_speed["mean"] if exit_speed else None,
        recoveryS=recovery - start if recovery is not None else None,
        recoveryEndS=recovery,
        recoveryStatus=status,
        recoveryLimitS=next_start,
        sourceRecords=sorted(
            set(
                (entry or {}).get("refs", [])
                + (turn or {}).get("refs", [])
                + (exit_speed or {}).get("refs", [])
            )
        ),
    )


def build_maneuver_analysis(records, *, meta, boats, route, passings, race):
    origin_ms = start_timestamp(race["startUtc"])
    gun = (start_timestamp(meta["race_start_utc"]) - origin_ms) / 1000
    route = sorted(route, key=lambda r: int(r["sequence"]))
    grouped, visits = defaultdict(list), defaultdict(list)
    for row in records:
        grouped[row["competitor_id"]].append(row)
    for row in passings:
        visits[row["competitor_id"]].append(row)
    tracks, crossings, classes, output_boats = {}, {}, {}, []
    for boat in boats:
        key = boat["competitor_id"]
        probe = assign_legs(
            [dict(race_id=meta["race_id"], competitor_id=key, timestamp_ms=origin_ms)],
            route,
            visits[key],
        )[0]
        if probe["leg_errors"]:
            crossings[key] = {}
        else:
            crossings[key] = {
                int(p["sequence"]): (int(p["timestamp_unix_ms"]) - origin_ms) / 1000
                for p in visits[key]
            }
        classes[key] = boat.get("class_id", "")
        tracks[key] = Track(grouped[key], origin_ms)
        display = next((b for b in race["boats"] if b["id"] == key), {})
        output_boats.append(
            dict(
                id=key,
                name=display.get("name")
                or boat.get("competitor_name")
                or boat.get("boat_name")
                or key,
                sail=display.get("sail") or boat.get("sail_number") or "",
                classId=classes[key],
            )
        )
    # Fixed common geometry for the whole retrospective analysis. This is route
    # advance, deliberately NOT wind-projected ranking or sailed distance.
    geometry = {}
    for row in sorted(records, key=lambda r: r["timestamp_ms"]):
        index = row.get("leg_index")
        if index in geometry or row.get("geometry_status") != "available":
            continue
        ends = []
        for side in ("origin", "destination"):
            points = row[f"geometry_{side}_points"]
            ends.append((mean(p[0] for p in points), mean(p[1] for p in points)))
        length, bearing = distance_and_bearing(*ends)
        if length > 0 and bearing is not None:
            geometry[index] = (ends[0], length, bearing)
    cumulative = [0.0]
    for index in range(len(route) - 1):
        cumulative.append(
            cumulative[-1] + geometry[index][1]
            if cumulative[-1] is not None and index in geometry
            else None
        )

    def leg_at(key, t):
        times = crossings[key]
        if 0 not in times or t < max(gun, times[0]):
            return None
        for i in range(len(route) - 1):
            if i in times and i + 1 in times and times[i] <= t < times[i + 1]:
                return i
        return None

    def progress(key, t):
        times = crossings[key]
        if 0 not in times or t < max(gun, times[0]):
            return None
        if len(route) - 1 in times and t >= times[len(route) - 1]:
            return cumulative[-1]
        leg = leg_at(key, t)
        if leg not in geometry or cumulative[leg] is None:
            return None
        p = tracks[key].xy(t)
        if p is None:
            return None
        origin, length, axis = geometry[leg]
        distance, bearing = distance_and_bearing(origin, p)
        along = distance * math.cos(math.radians(delta(bearing or 0, axis)))
        return cumulative[leg] + max(0, min(length, along))

    wind_rows = race.get("backendWind", [])
    wind_times = [w["t"] for w in wind_rows]

    def wind_at(t):
        i = bisect_right(wind_times, t) - 1
        w = wind_rows[i] if i >= 0 else None
        if (
            w is None
            or t - w["t"] >= race.get("source", {}).get("samplingSeconds", 5)
            or w.get("source") == "course_axis"
        ):
            return dict(fromDeg=None, source="unavailable", ageS=None)
        return dict(
            fromDeg=w.get("fromDeg"),
            source=w.get("source", "unavailable"),
            ageS=w["ageS"] + t - w["t"] if w.get("ageS") is not None else None,
        )

    events, marks = [], []
    for key, track in tracks.items():
        times = crossings[key]
        crossed = max(gun, times.get(0, math.inf))
        finish = min(
            track.intervals[-1]["end"] if track.intervals else crossed,
            times.get(len(route) - 1, math.inf),
        )
        turns = (
            detect_turns(track, crossed, finish, lambda t: leg_at(key, t), wind_at)
            if 0 in times and track.intervals
            else []
        )
        for i, turn in enumerate(turns):
            if turn["type"] == "course_change" or turn["leg"] is None:
                continue
            metrics = execution(
                track,
                turn,
                turns[i + 1]["start"] if i + 1 < len(turns) else finish,
                crossed,
            )
            event = dict(
                id=f"v1:{key}:{round(origin_ms + turn['start'] * 1000)}",
                boatId=key,
                **turn,
                **metrics,
            )
            event["markSequences"] = [
                seq
                for seq, t in times.items()
                if 0 < seq < len(route) - 1
                and turn["start"] - STABLE_S <= t <= turn["end"] + STABLE_S
            ]
            comparisons = []
            own_start = progress(key, turn["start"])
            own_ends = [
                progress(key, turn["start"] + 30),
                progress(key, metrics["recoveryEndS"])
                if metrics["recoveryEndS"] is not None
                else None,
            ]
            for other in tracks:
                if other == key or classes[other] != classes[key]:
                    continue
                other_start = progress(other, turn["start"])
                row = dict(
                    boatId=other,
                    startSeparationM=abs(own_start - other_start)
                    if own_start is not None and other_start is not None
                    else None,
                )
                for field, t, own_end in zip(
                    ("gain30M", "gainRecoveryM"),
                    (turn["start"] + 30, metrics["recoveryEndS"]),
                    own_ends,
                ):
                    other_end = progress(other, t) if t is not None else None
                    row[field] = (
                        (own_end - own_start) - (other_end - other_start)
                        if all(
                            v is not None
                            for v in (own_start, own_end, other_start, other_end)
                        )
                        else None
                    )
                comparisons.append(row)
            event["comparisons"] = comparisons
            events.append(event)
        for seq, t in sorted(times.items()):
            if not 0 < seq < len(route) - 1 or t < gun:
                continue
            # Small exact source intervals around each recorded passage allow
            # changing window sizes in the UI without sampling the display track.
            speeds = [
                [max(r["start"], crossed) - t, min(r["end"], finish) - t, r["speed"]]
                for r in track.intervals
                if r["end"] > max(t - MARK_WINDOW_MAX_S, crossed)
                and r["start"] < min(t + MARK_WINDOW_MAX_S, finish)
            ]
            marks.append(
                dict(
                    id=f"mark:{key}:{seq}",
                    boatId=key,
                    sequence=seq,
                    label=route[seq].get("control_short_name") or str(seq),
                    time=t,
                    leg=seq - 1,
                    speeds=speeds,
                )
            )
    return dict(
        version=VERSION,
        raceId=meta["race_id"],
        startMs=origin_ms,
        durationS=race.get(
            "duration", max((r["timestamp_ms"] - origin_ms) / 1000 for r in records)
        ),
        parameters=dict(
            stableSeconds=STABLE_S,
            stabilityDegrees=TOLERANCE_DEG,
            baselineSeconds=10,
            recoveryFraction=0.95,
            recoveryHoldSeconds=3,
            maxGapSeconds=MAX_GAP_S,
            maxMarkWindowSeconds=MARK_WINDOW_MAX_S,
        ),
        boats=output_boats,
        events=sorted(events, key=lambda e: (e["start"], e["boatId"])),
        marks=marks,
        geometryMethod="first_valid_geometry_per_leg_clipped_route_advance",
    )
