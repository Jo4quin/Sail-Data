"""Track-relative features from time-aligned course items, retaining provenance."""

import math
import re
from bisect import bisect_right
from collections import Counter, defaultdict

from sail_data.gps import distance_and_bearing

GEOMETRY_FIELDS = (
    "geometry_status",
    "geometry_origin_status",
    "geometry_destination_status",
    "geometry_origin_points",
    "geometry_destination_points",
    "geometry_origin_source_records",
    "geometry_destination_source_records",
    "geometry_origin_age_s",
    "geometry_destination_age_s",
    "geometry_uses_reconstructed_position",
    "geometry_uses_estimated_controls",
    *(
        f"geometry_{side}_{field}"
        for side in ("origin", "destination")
        for field in (
            "source",
            "decision",
            "reference_id",
            "reference_timestamp_ms",
            "reference_distance_m",
            "reported_status",
            "reported_points",
            "reported_source_records",
            "reported_age_s",
        )
    ),
    "leg_length_m",
    "leg_along_m",
    "leg_cross_m",
    "leg_progress",
    "leg_lateral_ratio",
    "next_control_center_distance_m",
    "next_control_center_distance_ratio",
    "next_control_distance_m",
    "next_control_distance_ratio",
)


def _point(latitude, longitude):
    try:
        lat, lon = float(latitude), float(longitude)
        if math.isfinite(lat) and math.isfinite(lon):
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                return (lat, lon)
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def resolve_control_identities(records, route):
    """Resolve direct item IDs or legacy control UUID + zero-based endpoint.

    Preserve raw fields. Only exact route identities are used, never names or
    spatial proximity. Ambiguous mappings remain unresolved. Route references
    explain each legacy resolution; repeated identical visits are harmless.
    """
    route = list(route)
    races = {r["race_id"] for r in route}
    if len(races) > 1:
        raise ValueError("Expected routes from one race")
    items, mappings = set(), defaultdict(dict)
    for control in route:
        ids = tuple(
            x.strip() for x in control.get("positioned_item_ids", "").split("|")
        )
        if not all(ids) or len(ids) not in (1, 2) or len(set(ids)) != len(ids):
            continue
        items.update(ids)
        mappings[control["control_id"]].setdefault(ids, []).append(
            control["source_record"]
        )
    output, counts = [], Counter()
    for original in records:
        if races and original["race_id"] not in races:
            raise ValueError("Control positions and route belong to different races")
        raw = original["positioned_item_id"]
        resolved, refs, status = None, [], "unknown_control_identity"
        if raw in items and (raw not in mappings or set(mappings[raw]) == {(raw,)}):
            resolved, status = raw, "item_id"
        elif raw in mappings:
            if raw in items or len(mappings[raw]) != 1:
                status = "ambiguous_control_mapping"
            else:
                ids, refs = next(iter(mappings[raw].items()))
                auxiliary = str(original.get("decoder_aux_value", ""))
                if re.fullmatch(r"[0-9]+", auxiliary) and int(auxiliary) < len(ids):
                    resolved, status = ids[int(auxiliary)], "control_id_and_endpoint"
                else:
                    status = "invalid_control_endpoint"
        output.append(
            {
                **original,
                "resolved_positioned_item_id": resolved,
                "control_identity_status": status,
                "control_identity_route_records": sorted(set(refs)),
            }
        )
        counts[status] += 1
    return output, dict(counts)


def build_control_tracks(records, race_id):
    """Index one race by item/time, retaining all duplicate source references.

    Different coordinates at the same instant produce an unusable entry, never
    keep-first/last. control_id is intentionally not the key: an item can be
    shared by multiple route controls. Malformed identity/time fails explicitly.
    """
    groups = defaultdict(lambda: defaultdict(list))
    counts = Counter()
    for row in records:
        if row["race_id"] != race_id or not row["positioned_item_id"]:
            raise ValueError("Expected identified course items from one race")
        counts["input_rows"] += 1
        item = row.get("resolved_positioned_item_id", row["positioned_item_id"])
        if item is None:
            counts["unresolved_identity_rows"] += 1
            continue
        if not re.fullmatch(r"[+-]?[0-9]+", str(row["timestamp_unix_ms"])):
            raise ValueError("Invalid control position timestamp")
        if type(row["source_record"]) is not int or row["source_record"] < 2:
            raise ValueError("Invalid control position source_record")
        point = _point(row["latitude"], row["longitude"])
        groups[item][int(row["timestamp_unix_ms"])].append(
            (point, row["source_record"])
        )
        counts["invalid_coordinate_rows"] += point is None
    tracks = {}
    for item, by_time in groups.items():
        times, entries = [], []
        for timestamp, observations in sorted(by_time.items()):
            unique = {point for point, _ in observations}
            point = observations[0][0]
            status = "available"
            if len(unique) > 1:
                point, status = None, "conflicting_control_positions"
            elif point is None:
                status = "invalid_control_position"
            counts[status + "_keys"] += 1
            counts["duplicate_rows"] += len(observations) - 1
            times.append(timestamp)
            entries.append((point, sorted(ref for _, ref in observations), status))
        tracks[item] = (times, entries)
    return {"race_id": race_id, "tracks": tracks, "counts": dict(counts)}


def _control_at(control, timestamp, tracks, max_age_ms):
    ids = [item.strip() for item in control.get("positioned_item_ids", "").split("|")]
    result = {"points": [], "refs": [], "age_s": None, "status": "available"}
    if len(ids) not in (1, 2) or not all(ids) or len(set(ids)) != len(ids):
        result["status"] = "unsupported_control_geometry"
        return result
    ages, issues = [], []
    for item in ids:
        times, entries = tracks.get(item, ([], []))
        index = bisect_right(times, timestamp) - 1
        if index < 0:
            issues.append("no_prior_control_position")
            continue
        point, refs, status = entries[index]
        age = timestamp - times[index]
        ages.append(age / 1000)
        result["refs"].extend(refs)
        if status != "available":
            issues.append(status)
        elif age > max_age_ms:
            issues.append("stale_control_position")
        else:
            result["points"].append(point)
    result["age_s"] = max(ages) if ages else None
    if issues:
        result["status"] = "+".join(sorted(set(issues)))
        # Do not turn half a gate into a single point.
        result["points"] = []
    return result


def add_course_features(
    records,
    route,
    control_tracks,
    *,
    max_control_age_ms=10000,
    control_references=(),
    race_start_ms=None,
):
    """Add projected progress, signed lateral offset and destination distances.

    Spherical azimuthal-equidistant local plane anchored at the first origin
    item. Two-item controls use the midpoint in that plane. Positive cross-track
    is left looking from origin to destination. Ratios are never clipped.
    Reported geometry uses past/exact samples. Qualified point references use
    retrospective fleet passages; reported geometry stays available for review.
    When race_start_ms is supplied, the origin of leg 0 is fixed at the start
    signal, using only samples available then. Later control visits stay dynamic.
    """
    if type(max_control_age_ms) is not int or max_control_age_ms < 0:
        raise ValueError("max_control_age_ms must be a nonnegative integer")
    if race_start_ms is not None and type(race_start_ms) is not int:
        raise ValueError("race_start_ms must be an integer or None")
    references = {}
    for reference in control_references:
        if reference["race_id"] != control_tracks["race_id"]:
            raise ValueError("Control reference belongs to another race")
        key = (reference["route_id"], reference["sequence"])
        if key in references:
            raise ValueError("Duplicate control reference sequence")
        references[key] = reference
    controls = {}
    for control in route:
        if control["race_id"] != control_tracks["race_id"]:
            raise ValueError("Route and control tracks belong to different races")
        key = (control["route_id"], int(control["sequence"]))
        if key in controls:
            raise ValueError("Duplicate route sequence")
        controls[key] = control
    output = []
    for original in records:
        if original["race_id"] != control_tracks["race_id"]:
            raise ValueError("Telemetry and control tracks belong to different races")
        row = {**original, **dict.fromkeys(GEOMETRY_FIELDS)}
        row.update(
            geometry_status="no_assigned_leg",
            geometry_origin_points=[],
            geometry_destination_points=[],
            geometry_origin_source_records=[],
            geometry_destination_source_records=[],
            geometry_uses_estimated_controls=False,
            geometry_uses_reconstructed_position=(
                row.get("gps_position_quality") == "interpolated_isolated_spike"
            ),
        )
        output.append(row)
        if row.get("leg_status") != "assigned":
            continue
        key = (row["route_id"], row["leg_index"])
        following = (row["route_id"], row["leg_index"] + 1)
        if key not in controls or following not in controls:
            row["geometry_status"] = "missing_route_control"
            continue
        resolved = []
        for label, control in (
            ("origin", controls[key]),
            ("destination", controls[following]),
        ):
            result = _control_at(
                control,
                row["timestamp_ms"],
                control_tracks["tracks"],
                max_control_age_ms,
            )
            prefix = "geometry_" + label + "_"
            row[prefix + "reported_status"] = result["status"]
            row[prefix + "reported_points"] = result["points"]
            row[prefix + "reported_source_records"] = result["refs"]
            row[prefix + "reported_age_s"] = result["age_s"]
            row[prefix + "source"] = (
                "reported" if result["status"] == "available" else "unavailable"
            )
            row[prefix + "decision"] = "no_eligible_reference"
            reference = references.get((control["route_id"], int(control["sequence"])))
            if reference:
                if reference["control_id"] != control["control_id"]:
                    raise ValueError("Reference control does not match route sequence")
                row[prefix + "reference_id"] = reference["reference_id"]
            ids = [x.strip() for x in control.get("positioned_item_ids", "").split("|")]
            if (
                race_start_ms is not None
                and row["timestamp_ms"] >= race_start_ms
                and row["leg_index"] == 0
                and label == "origin"
            ):
                result = _control_at(
                    control, race_start_ms, control_tracks["tracks"], max_control_age_ms
                )
                row[prefix + "reference_timestamp_ms"] = race_start_ms
                row[prefix + "source"] = (
                    "reported_at_start"
                    if result["status"] == "available"
                    else "unavailable"
                )
                row[prefix + "decision"] = "initial_control_fixed_at_start"
            elif len(ids) != 1 or not ids[0]:
                row[prefix + "decision"] = "line_or_unsupported_control_preserved"
            elif reference and reference["selection_status"] == "eligible":
                point = (reference["latitude"], reference["longitude"])
                disagreement = (
                    distance_and_bearing(result["points"][0], point)[0]
                    if result["status"] == "available"
                    else None
                )
                row[prefix + "reference_distance_m"] = disagreement
                if (
                    disagreement is None
                    or disagreement > reference["replacement_distance_m"]
                ):
                    row[prefix + "source"] = "estimated_passages"
                    row[prefix + "decision"] = (
                        "reported_unavailable"
                        if disagreement is None
                        else "reported_disagrees"
                    )
                    result = {
                        "status": "available",
                        "points": [point],
                        "refs": [],
                        "age_s": None,
                    }
                    row["geometry_uses_estimated_controls"] = True
                else:
                    row[prefix + "decision"] = "reported_consistent"
            row["geometry_" + label + "_status"] = result["status"]
            row["geometry_" + label + "_points"] = result["points"]
            row["geometry_" + label + "_source_records"] = result["refs"]
            row["geometry_" + label + "_age_s"] = result["age_s"]
            resolved.append(result)
        if any(r["status"] != "available" for r in resolved):
            row["geometry_status"] = "unavailable_control_geometry"
            continue
        boat = _point(row.get("latitude_clean"), row.get("longitude_clean"))
        if boat is None:
            row["geometry_status"] = "invalid_boat_position"
            continue
        origin, destination = (r["points"] for r in resolved)
        projected = []
        for point in origin + destination + [boat]:
            distance, bearing = distance_and_bearing(origin[0], point)
            angle = math.radians(bearing or 0)
            projected.append((distance * math.sin(angle), distance * math.cos(angle)))
        a_points = projected[: len(origin)]
        b_points = projected[len(origin) : -1]
        ax, ay = (sum(p[j] for p in a_points) / len(a_points) for j in (0, 1))
        bx, by = (sum(p[j] for p in b_points) / len(b_points) for j in (0, 1))
        px, py = projected[-1]
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        if length < 1e-8:
            row["geometry_status"] = "zero_length_leg"
            continue
        along = ((px - ax) * dx + (py - ay) * dy) / length
        cross = (dx * (py - ay) - dy * (px - ax)) / length
        center_distance = math.hypot(px - bx, py - by)
        # Distance to the finite destination segment (or a single buoy).
        sx, sy = b_points[0]
        ex, ey = b_points[-1]
        segment_sq = (ex - sx) ** 2 + (ey - sy) ** 2
        fraction = (
            min(1, max(0, ((px - sx) * (ex - sx) + (py - sy) * (ey - sy)) / segment_sq))
            if segment_sq
            else 0
        )
        control_distance = math.hypot(
            px - sx - fraction * (ex - sx), py - sy - fraction * (ey - sy)
        )
        row.update(
            geometry_status="available",
            leg_length_m=length,
            leg_along_m=along,
            leg_cross_m=cross,
            leg_progress=along / length,
            leg_lateral_ratio=cross / length,
            next_control_center_distance_m=center_distance,
            next_control_center_distance_ratio=center_distance / length,
            next_control_distance_m=control_distance,
            next_control_distance_ratio=control_distance / length,
        )
    return output
