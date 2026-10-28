"""Small, immutable cleaning steps. Times and gap parameters are milliseconds."""

import math
import re
from bisect import bisect_left
from statistics import median


def prepare_trajectory(records, *, exclusion_gap_ms=72_000_000, max_gap_ms=10_000):
    """Sort one race/boat, mark segments and exclusion, retaining all source rows."""
    if not 0 < max_gap_ms <= exclusion_gap_ms:
        raise ValueError("Require 0 < max_gap_ms <= exclusion_gap_ms")
    rows = []
    identity = None
    source_records = set()
    for record in records:
        key = (record["race_id"], record["competitor_id"])
        if not all(key) or (identity is not None and key != identity):
            raise ValueError("Expected one identified race/boat trajectory")
        identity = key
        reference = record["source_record"]
        if (
            not isinstance(reference, int)
            or reference < 2
            or reference in source_records
        ):
            raise ValueError("Expected unique CSV source record numbers >= 2")
        source_records.add(reference)
        raw_time = str(record["timestamp_unix_ms"])
        if not re.fullmatch(r"[+-]?[0-9]+", raw_time):
            raise ValueError("Invalid timestamp; resolve before preparing trajectory")
        raw_speed = record["speed_kmh"]
        issue = "missing" if raw_speed is None or not str(raw_speed).strip() else None
        try:
            speed = float(raw_speed)
            if not math.isfinite(speed) or speed < 0:
                raise ValueError
        except (TypeError, ValueError):
            speed = None
            issue = issue or "invalid"
        rows.append(
            {
                **record,
                "timestamp_ms": int(raw_time),
                "speed_kmh_parsed": speed,
                "speed_input_issue": issue,
            }
        )
    rows.sort(key=lambda row: row["timestamp_ms"])
    segment, largest_gap, previous = 0, 0, None
    for row in rows:
        dt = None if previous is None else row["timestamp_ms"] - previous
        if dt == 0:
            raise ValueError("Duplicate timestamp; resolve conflict before cleaning")
        if dt is not None:
            largest_gap = max(largest_gap, dt)
            segment += dt > max_gap_ms
        row.update(
            delta_t_ms=dt,
            segment_id=segment,
            interval_usable=dt is not None and dt <= max_gap_ms,
        )
        previous = row["timestamp_ms"]
    reason = "gap_over_20h" if largest_gap > exclusion_gap_ms else None
    # Keep the configured threshold explicit, including when it differs from 20h.
    if reason and exclusion_gap_ms != 72_000_000:
        reason = "gap_over_exclusion_limit"
    return {
        "rows": rows,
        "exclusion_reason": reason,
        "max_gap_ms": largest_gap,
        "parameters": {"exclusion_gap_ms": exclusion_gap_ms, "max_gap_ms": max_gap_ms},
    }


def flag_fleet_speeds(records, *, delta_fraction=0.5, minimum_boats=3):
    """Legacy experiment, no longer used by the active pipeline.

    Compare original speeds at the same race/route/leg/time; never impute.

    Requires a reliable route_id and zero-based leg_index (origin control's
    sequence). Missing/invalid leg assignment is explicitly not evaluated.
    """
    if not math.isfinite(delta_fraction) or delta_fraction < 0 or minimum_boats < 3:
        raise ValueError("Require nonnegative finite delta and at least three boats")
    rows = [dict(row) for row in records]
    cohorts, identities = {}, set()
    for row in rows:
        if row.get("speed_input_issue") == "suspect":
            row["speed_input_issue"] = None
        identity = (row["race_id"], row["timestamp_ms"], row["competitor_id"])
        if identity in identities:
            raise ValueError("Duplicate race/boat/time in fleet comparison")
        identities.add(identity)
        leg = row.get("leg_index")
        if not row.get("route_id") or type(leg) is not int or leg < 0:
            continue
        key = (row["race_id"], row["route_id"], leg, row["timestamp_ms"])
        value = row["speed_kmh_parsed"]
        if value is not None:
            cohorts.setdefault(key, []).append(value)
    references = {}
    for key, speeds in cohorts.items():
        center = median(speeds)
        status = (
            "insufficient_boats"
            if len(speeds) < minimum_boats
            else "zero_median"
            if center == 0
            else "evaluated"
        )
        references[key] = (len(speeds), center, status)
    for row in rows:
        leg = row.get("leg_index")
        if not row.get("route_id") or type(leg) is not int or leg < 0:
            count, center, status = 0, None, "unknown_leg"
        else:
            count, center, status = references.get(
                (row["race_id"], row["route_id"], leg, row["timestamp_ms"]),
                (0, None, "insufficient_boats"),
            )
        limit = center * (1 + delta_fraction) if status == "evaluated" else None
        value = row["speed_kmh_parsed"]
        suspect = (
            value is not None
            and limit is not None
            and value > limit
            and not math.isclose(value, limit, rel_tol=1e-12, abs_tol=0)
        )
        row.update(
            fleet_boats=count,
            fleet_median_kmh=center,
            fleet_limit_kmh=limit,
            speed_detector_status=status,
            speed_suspect=suspect,
        )
        if suspect:
            row["speed_input_issue"] = "suspect"
    return rows


def reconstruct_speeds(records, *, normal_gap_ms=5_000, max_gap_ms=10_000):
    """Fill missing/invalid/suspect speeds using original anchors only.

    Requires a sorted, unique, non-excluded single race/boat trajectory.
    Interior limit applies to the entire anchor-to-anchor interval. Edge limit
    applies to distance from the target to its only anchor. No rows are created.
    """
    if not 0 < normal_gap_ms <= max_gap_ms:
        raise ValueError("Require 0 < normal_gap_ms <= max_gap_ms")
    rows = [dict(row) for row in records]
    keys = {(row["race_id"], row["competitor_id"]) for row in rows}
    if len(keys) > 1 or any(
        a["timestamp_ms"] >= b["timestamp_ms"] for a, b in zip(rows, rows[1:])
    ):
        raise ValueError("Expected a sorted unique single race/boat trajectory")
    anchors = [
        i
        for i, row in enumerate(rows)
        if row["speed_kmh_parsed"] is not None and not row.get("speed_suspect", False)
    ]
    for i, row in enumerate(rows):
        value = row["speed_kmh_parsed"]
        usable = value is not None and not row.get("speed_suspect", False)
        references, future = [], False
        quality = "observed" if usable else "unavailable_no_anchor"
        if usable:
            references = [row["source_record"]]
        else:
            value = None
            right = bisect_left(anchors, i)
            left_index = anchors[right - 1] if right > 0 else None
            right_index = anchors[right] if right < len(anchors) else None
            if left_index is not None and right_index is not None:
                left, following = rows[left_index], rows[right_index]
                span = following["timestamp_ms"] - left["timestamp_ms"]
                quality = "unavailable_gap"
                if span <= max_gap_ms:
                    fraction = (row["timestamp_ms"] - left["timestamp_ms"]) / span
                    value = left["speed_kmh_parsed"] + fraction * (
                        following["speed_kmh_parsed"] - left["speed_kmh_parsed"]
                    )
                    quality = "linear" if span <= normal_gap_ms else "linear_extended"
                    references = [left["source_record"], following["source_record"]]
                    future = True
            elif left_index is not None or right_index is not None:
                anchor = rows[left_index if left_index is not None else right_index]
                distance = abs(row["timestamp_ms"] - anchor["timestamp_ms"])
                quality = "unavailable_gap"
                if distance <= max_gap_ms:
                    value = anchor["speed_kmh_parsed"]
                    quality = (
                        "nearest_edge"
                        if distance <= normal_gap_ms
                        else "nearest_edge_extended"
                    )
                    references = [anchor["source_record"]]
                    future = anchor["timestamp_ms"] > row["timestamp_ms"]
        row.update(
            speed_kmh_clean=value,
            speed_quality=quality,
            speed_reference_records=references,
            speed_uses_future_data=future,
        )
    return rows
