"""Retrospective isolated GPS-spike review, independent of fleet speeds."""

import math

EARTH_RADIUS_M = 6_371_008.8
GPS_FIELDS = (
    "gps_latitude_raw",
    "gps_longitude_raw",
    "gps_coordinate_status",
    "gps_distance_m_raw",
    "gps_speed_kmh_raw",
    "gps_course_deg_raw",
    "gps_reported_minus_derived_kmh",
    "gps_candidate",
    "gps_review_status",
    "gps_speed_threshold_kmh",
    "reported_speed_threshold_kmh",
    "gps_extreme_fence_kmh",
    "gps_return_ratio",
    "latitude_clean",
    "longitude_clean",
    "gps_position_quality",
    "gps_position_reference_records",
    "gps_review_mode",
    "gps_distance_m",
    "gps_speed_kmh",
    "gps_course_deg",
    "gps_uses_reconstructed_positions",
)


def distance_and_bearing(a, b):
    """Spherical great-circle distance (m), initial bearing [0, 360), or None at rest."""
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    dl = math.radians((b[1] - a[1] + 180) % 360 - 180)
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dl / 2) ** 2
    )
    distance = 2 * EARTH_RADIUS_M * math.asin(math.sqrt(min(1, max(0, h))))
    bearing = (
        None
        if distance < 1e-8
        else math.degrees(
            math.atan2(
                math.sin(dl) * math.cos(lat2),
                math.cos(lat1) * math.sin(lat2)
                - math.sin(lat1) * math.cos(lat2) * math.cos(dl),
            )
        )
        % 360
    )
    return distance, bearing


def review_gps(
    records,
    *,
    percentile=0.95,
    return_ratio=0.1,
    max_gap_ms=10_000,
    minimum_intervals=20,
):
    """Review one sorted trajectory; repair only isolated extreme out-and-back spikes.

    P95 selects candidates, not errors. Repairs require two extreme adjacent GPS
    speeds, a small net displacement, normal outside intervals, and anchors <=10 s
    apart. Only original observations are used for detection; no iterative repair.
    """
    if (
        not 0.5 < percentile < 1
        or not 0 < return_ratio < 1
        or max_gap_ms <= 0
        or type(minimum_intervals) is not int
        or minimum_intervals < 20
    ):
        raise ValueError("Invalid GPS review parameters")
    rows = [dict(r) for r in records]
    if len({(r["race_id"], r["competitor_id"]) for r in rows}) > 1:
        raise ValueError("Expected one race/boat")
    if any(a["timestamp_ms"] >= b["timestamp_ms"] for a, b in zip(rows, rows[1:])):
        raise ValueError("Expected strictly increasing timestamps")
    points, speeds, intervals = [], [], []
    for i, row in enumerate(rows):
        point, status = None, "valid"
        try:
            lat, lon = float(row.get("latitude", "")), float(row.get("longitude", ""))
            if (
                not math.isfinite(lat)
                or not math.isfinite(lon)
                or not -90 <= lat <= 90
                or not -180 <= lon <= 180
            ):
                raise ValueError
            point = (lat, lon)
        except (TypeError, ValueError):
            status = "missing_or_invalid"
        points.append(point)
        dt = None if i == 0 else row["timestamp_ms"] - rows[i - 1]["timestamp_ms"]
        intervals.append(dt)
        distance = bearing = speed = None
        if (
            point is not None
            and i > 0
            and points[i - 1] is not None
            and dt <= max_gap_ms
        ):
            distance, bearing = distance_and_bearing(points[i - 1], point)
            speed = distance / dt * 3600
        speeds.append(speed)
        reported = row["speed_kmh_parsed"]
        row.update(
            gps_latitude_raw=point[0] if point else None,
            gps_longitude_raw=point[1] if point else None,
            gps_coordinate_status=status,
            gps_distance_m_raw=distance,
            gps_speed_kmh_raw=speed,
            gps_course_deg_raw=bearing,
            gps_reported_minus_derived_kmh=reported - speed
            if reported is not None and speed is not None
            else None,
            latitude_clean=point[0] if point else None,
            longitude_clean=point[1] if point else None,
            gps_position_quality="observed" if point else "unavailable",
            gps_position_reference_records=[row["source_record"]] if point else [],
            gps_review_mode="retrospective",
            gps_return_ratio=None,
            speed_suspect=False,
        )
    gps_sample = sorted(v for v in speeds if v is not None)
    reported_sample = sorted(
        r["speed_kmh_parsed"] for r in rows if r["speed_kmh_parsed"] is not None
    )
    # Nearest-rank empirical quantiles; no normality assumption or probability claim.
    threshold = (
        gps_sample[math.ceil(percentile * len(gps_sample)) - 1] if gps_sample else None
    )
    reported_threshold = (
        reported_sample[math.ceil(percentile * len(reported_sample)) - 1]
        if reported_sample
        else None
    )
    fence = None
    if gps_sample:
        q1, q3 = [gps_sample[math.ceil(q * len(gps_sample)) - 1] for q in (0.25, 0.75)]
        fence = max(threshold, q3 + 3 * (q3 - q1))
    baseline_ok = len(gps_sample) >= minimum_intervals and threshold > 0
    proposed = set()
    for i, row in enumerate(rows):
        incoming = speeds[i]
        outgoing = speeds[i + 1] if i + 1 < len(rows) else None
        reported = row["speed_kmh_parsed"]
        candidate = (
            reported is not None
            and reported_threshold is not None
            and reported > reported_threshold
        ) or any(
            v is not None and threshold is not None and v > threshold
            for v in (incoming, outgoing)
        )
        row.update(
            gps_candidate=candidate,
            gps_speed_threshold_kmh=threshold,
            reported_speed_threshold_kmh=reported_threshold,
            gps_extreme_fence_kmh=fence,
            gps_review_status="not_selected",
        )
        if not candidate:
            continue
        row["gps_review_status"] = (
            "insufficient_baseline" if not baseline_ok else "no_isolated_spike_evidence"
        )
        if not baseline_ok:
            continue
        if i < 2 or i + 2 >= len(rows):
            row["gps_review_status"] = "insufficient_context"
            continue
        leg_labels = {
            (r.get("route_id"), r.get("leg_index")) for r in rows[i - 2 : i + 3]
        }
        if len(leg_labels) > 1 and any(leg is not None for _, leg in leg_labels):
            row["gps_review_status"] = "control_transition_context"
            continue
        if any(p is None for p in points[i - 2 : i + 3]) or any(
            v is None for v in speeds[i - 1 : i + 3]
        ):
            row["gps_review_status"] = "invalid_or_discontinuous_context"
            continue
        span = rows[i + 1]["timestamp_ms"] - rows[i - 1]["timestamp_ms"]
        if span > max_gap_ms:
            row["gps_review_status"] = "anchors_too_far_apart"
            continue
        bridge, _ = distance_and_bearing(points[i - 1], points[i + 1])
        detour = rows[i]["gps_distance_m_raw"] + rows[i + 1]["gps_distance_m_raw"]
        ratio = bridge / detour if detour else 1.0
        row["gps_return_ratio"] = ratio
        if (
            incoming > fence
            and outgoing > fence
            and ratio <= return_ratio
            and bridge / span * 3600 <= threshold
            and speeds[i - 1] <= threshold
            and speeds[i + 2] <= threshold
        ):
            proposed.add(i)
    repaired = set()
    for i in sorted(proposed):
        if any(j in proposed for j in (i - 2, i - 1, i + 1, i + 2)):
            rows[i]["gps_review_status"] = "ambiguous_multiple_spikes"
            continue
        a, b = points[i - 1], points[i + 1]
        fraction = (rows[i]["timestamp_ms"] - rows[i - 1]["timestamp_ms"]) / (
            rows[i + 1]["timestamp_ms"] - rows[i - 1]["timestamp_ms"]
        )
        longitude_delta = (b[1] - a[1] + 180) % 360 - 180
        rows[i].update(
            latitude_clean=a[0] + fraction * (b[0] - a[0]),
            longitude_clean=(a[1] + fraction * longitude_delta + 180) % 360 - 180,
            gps_position_quality="interpolated_isolated_spike",
            gps_review_status="isolated_return_spike",
            gps_position_reference_records=[
                rows[i - 1]["source_record"],
                rows[i + 1]["source_record"],
            ],
        )
        repaired.add(i)
    for i, row in enumerate(rows):
        distance, speed, bearing = (
            row["gps_distance_m_raw"],
            speeds[i],
            row["gps_course_deg_raw"],
        )
        affected = i in repaired or i - 1 in repaired
        if affected:
            a = (rows[i - 1]["latitude_clean"], rows[i - 1]["longitude_clean"])
            b = (row["latitude_clean"], row["longitude_clean"])
            distance, bearing = distance_and_bearing(a, b)
            speed = distance / intervals[i] * 3600
            row.update(speed_suspect=True, speed_input_issue="gps_spike_interval")
        row.update(
            gps_distance_m=distance,
            gps_speed_kmh=speed,
            gps_course_deg=bearing,
            gps_uses_reconstructed_positions=affected,
        )
    return rows
