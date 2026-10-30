"""Retrospective route-leg assignment from source control passings."""

import re
from bisect import bisect_right


def assign_legs(records, route, passings):
    """Annotate one boat/race using confirmed consecutive control intervals.

    Inputs retain CSV source_record references. Telemetry needs timestamp_ms;
    route/passings use their original CSV fields. No input is modified.
    Intervals include their start and exclude their end. Missing next passings
    never imply that a boat stayed indefinitely in the last observed leg.
    """
    rows = [dict(row) for row in records]
    if not rows:
        return []
    identity = (rows[0]["race_id"], rows[0]["competitor_id"])
    if any((r["race_id"], r["competitor_id"]) != identity for r in rows):
        raise ValueError("Expected one race/boat")
    route = list(route)
    if (
        len(route) < 2
        or {r["race_id"] for r in route} != {identity[0]}
        or len({r["route_id"] for r in route}) != 1
        or any(not r["route_id"] or not r["control_id"] for r in route)
    ):
        raise ValueError("Expected one valid route for the telemetry race")
    if any(not re.fullmatch(r"[0-9]+", str(r["sequence"])) for r in route):
        raise ValueError("Invalid route sequence")
    route = sorted(route, key=lambda r: int(r["sequence"]))
    if [int(r["sequence"]) for r in route] != list(range(len(route))):
        raise ValueError("Route sequence must be unique and contiguous from zero")
    visits, errors = [], set()
    for passing in passings:
        if (passing["race_id"], passing["competitor_id"]) != identity:
            raise ValueError("Passing belongs to another race/boat")
        if not re.fullmatch(r"[0-9]+", str(passing["sequence"])) or not re.fullmatch(
            r"[+-]?[0-9]+", str(passing["timestamp_unix_ms"])
        ):
            errors.add("invalid_passing_number")
            continue
        sequence = int(passing["sequence"])
        if (
            sequence >= len(route)
            or passing["control_id"] != route[sequence]["control_id"]
        ):
            errors.add("passing_route_mismatch")
            continue
        visits.append((sequence, int(passing["timestamp_unix_ms"]), passing))
    visits.sort(key=lambda visit: visit[0])
    if len({v[0] for v in visits}) != len(visits):
        errors.add("duplicate_passing_sequence")
    times = [v[1] for v in visits]
    if any(a >= b for a, b in zip(times, times[1:])):
        errors.add("nonincreasing_passing_times")
    for row in rows:
        row.update(
            route_id=route[0]["route_id"],
            leg_index=None,
            leg_status="missing_passings",
            leg_errors=sorted(errors),
            leg_start_timestamp_ms=None,
            leg_end_timestamp_ms=None,
            next_control_id=None,
            leg_elapsed_s=None,
            leg_passing_source_records=[],
            leg_route_source_records=[],
            leg_assignment_mode="retrospective",
        )
        if errors:
            row["leg_status"] = "invalid_passings"
            continue
        if not visits:
            continue
        index = bisect_right(times, row["timestamp_ms"]) - 1
        if index < 0:
            row["leg_status"] = "before_first_passing"
            continue
        sequence, start, passing = visits[index]
        if sequence == len(route) - 1:
            row["leg_status"] = "after_last_control"
            row["leg_passing_source_records"] = [passing["source_record"]]
            continue
        if index + 1 == len(visits) or visits[index + 1][0] != sequence + 1:
            row["leg_status"] = "missing_next_passing"
            row["leg_passing_source_records"] = [passing["source_record"]]
            continue
        _, end, following = visits[index + 1]
        row.update(
            leg_index=sequence,
            leg_status="assigned",
            leg_start_timestamp_ms=start,
            leg_end_timestamp_ms=end,
            next_control_id=route[sequence + 1]["control_id"],
            leg_elapsed_s=(row["timestamp_ms"] - start) / 1000,
            leg_passing_source_records=[
                passing["source_record"],
                following["source_record"],
            ],
            leg_route_source_records=[
                route[sequence]["source_record"],
                route[sequence + 1]["source_record"],
            ],
        )
    return rows
