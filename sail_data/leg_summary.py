"""Retrospective leg totals from recorded passages and full-resolution clean GPS."""

import math
from collections import defaultdict
from datetime import datetime

from sail_data.gps import distance_and_bearing
from sail_data.legs import assign_legs

VERSION = "leg-summary-1"


def start_timestamp(value):
    return round(
        datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000
    )


def _position(row):
    values = row.get("latitude_clean"), row.get("longitude_clean")
    if not all(type(v) in (int, float) and math.isfinite(v) for v in values):
        return None
    return values if abs(values[0]) <= 90 and abs(values[1]) <= 180 else None


def build_leg_summary(records, *, meta, boats, route, passings):
    """Summarize each class separately, including valid passages without GPS.

    First-leg duration starts at the gun; later legs start at each boat's passage.
    Adjacent clean GPS intervals <=10 s in one segment are clipped at passage
    times, assuming constant speed within that interval. Never bridge a hole or
    extrapolate. Mean speed is distance / observed duration, not sample mean.
    Ranks use competition ties (1, 1, 3), with population reported at each mark.
    """
    gun = start_timestamp(meta["race_start_utc"])
    route = sorted(route, key=lambda r: int(r["sequence"]))
    if len({b["competitor_id"] for b in boats}) != len(boats):
        raise ValueError("Duplicate boat in leg summary")
    tracks, visits = defaultdict(list), defaultdict(list)
    for row in records:
        tracks[row["competitor_id"]].append(row)
    for row in passings:
        visits[row["competitor_id"]].append(row)
    passages, errors = {}, {}
    for boat in boats:
        key = boat["competitor_id"]
        # Reuse the pipeline's route/passages validation, including repeated marks.
        probe = assign_legs(
            [dict(race_id=meta["race_id"], competitor_id=key, timestamp_ms=gun)],
            route,
            visits[key],
        )[0]
        errors[key] = probe["leg_errors"]
        passages[key] = (
            {} if errors[key] else {int(p["sequence"]): p for p in visits[key]}
        )
    populations = defaultdict(list)
    for boat in boats:
        for sequence, passage in passages[boat["competitor_id"]].items():
            timestamp = int(passage["timestamp_unix_ms"])
            if timestamp >= gun:
                populations[boat.get("class_id", ""), sequence].append(timestamp)
    output = []
    for boat in boats:
        key, class_id = boat["competitor_id"], boat.get("class_id", "")
        track = sorted(tracks[key], key=lambda r: r["timestamp_ms"])
        intervals = []
        for a, b in zip(track, track[1:]):
            dt = b["timestamp_ms"] - a["timestamp_ms"]
            pa, pb = _position(a), _position(b)
            if (
                0 < dt <= 10000
                and a.get("segment_id") is not None
                and a.get("segment_id") == b.get("segment_id")
                and pa is not None
                and pb is not None
            ):
                intervals.append(
                    (
                        a["timestamp_ms"],
                        b["timestamp_ms"],
                        distance_and_bearing(pa, pb)[0],
                    )
                )
        legs = []
        for index, (origin, destination) in enumerate(zip(route, route[1:])):
            p0, p1 = passages[key].get(index), passages[key].get(index + 1)
            start = (
                gun
                if index == 0 and not errors[key]
                else (int(p0["timestamp_unix_ms"]) if p0 else None)
            )
            end = int(p1["timestamp_unix_ms"]) if p1 else None
            if start is not None and start < gun:
                start = None
            if end is not None and end < gun:
                end = None
            duration = (
                (end - start) / 1000
                if start is not None and end is not None and end > start
                else None
            )
            observed, distance = 0.0, 0.0
            if duration is not None:
                for a, b, meters in intervals:
                    overlap = max(0, min(b, end) - max(a, start))
                    observed += overlap / 1000
                    distance += meters * overlap / (b - a)
            fleet = populations[class_id, index + 1]
            start_fleet = populations[class_id, index]
            end_gap = (end - min(fleet)) / 1000 if end is not None and fleet else None
            start_gap = (
                0
                if index == 0 and start is not None
                else (
                    (start - min(start_fleet)) / 1000
                    if start is not None and start_fleet
                    else None
                )
            )
            legs.append(
                dict(
                    leg=index,
                    fromLabel=origin.get("control_short_name")
                    or ("Largada" if index == 0 else str(index)),
                    toLabel=destination.get("control_short_name")
                    or ("Llegada" if index == len(route) - 2 else str(index + 1)),
                    startMs=start,
                    endMs=end,
                    durationS=duration,
                    observedS=observed,
                    coverage=observed / duration if duration else None,
                    distanceM=distance if observed else None,
                    meanSpeedKnots=distance / observed * 3600 / 1852
                    if observed
                    else None,
                    passageRank=1 + sum(t < end for t in fleet)
                    if end is not None
                    else None,
                    rankedBoats=len(fleet),
                    leaderGapS=end_gap,
                    leaderGapChangeS=end_gap - start_gap
                    if duration is not None
                    and end_gap is not None
                    and start_gap is not None
                    else None,
                    passingSourceRecords=[p["source_record"] for p in (p0, p1) if p],
                    status="invalid_passages"
                    if errors[key]
                    else "missing_passage"
                    if duration is None
                    else "complete"
                    if observed >= duration - 1e-6
                    else "partial_gps",
                )
            )
        output.append(dict(boatId=key, classId=class_id, legs=legs))
    return dict(version=VERSION, firstLegStart="gun", maxGpsGapS=10, boats=output)
