"""Classify a leg's geometric direction relative to an explicitly supplied wind."""

import math

from sail_data.gps import distance_and_bearing


def _points(value):
    if not isinstance(value, (list, tuple)) or len(value) not in (1, 2):
        return None
    points = []
    for pair in value:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            return None
        if any(isinstance(v, bool) for v in pair):
            return None
        try:
            lat, lon = map(float, pair)
        except (TypeError, ValueError, OverflowError):
            return None
        if not (math.isfinite(lat) and math.isfinite(lon)):
            return None
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None
        points.append((lat, lon))
    return points


def classify_leg_geometry(
    origin_points,
    destination_points,
    *,
    wind_from_deg,
    upwind_max_deg=60.0,
    downwind_min_deg=120.0,
):
    """Return upwind/reach/downwind using a common leg axis, not boat headings.

    Thresholds are configurable experimental defaults. Upwind includes its upper
    bound; downwind includes its lower bound. Wind FROM and course bearings
    use north=0, clockwise. Missing/invalid geometry or wind yields a reason.
    No inference of the first upwind leg, course family, wind or control role.
    """
    limits = (upwind_max_deg, downwind_min_deg)
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in limits):
        raise ValueError("Angular thresholds must be finite numbers")
    if not 0 < upwind_max_deg < downwind_min_deg < 180:
        raise ValueError("Expected 0 < upwind_max_deg < downwind_min_deg < 180")
    result = {
        "leg_type": None,
        "leg_type_status": "invalid_control_geometry",
        "leg_type_method": "axis_relative_to_wind",
        "leg_axis_deg": None,
        "leg_wind_angle_deg": None,
        "leg_type_wind_from_deg": None,
        "leg_type_parameters": {
            "upwind_max_deg": upwind_max_deg,
            "downwind_min_deg": downwind_min_deg,
        },
    }
    origin, destination = _points(origin_points), _points(destination_points)
    if origin is None or destination is None:
        return result
    centers = []
    for control in (origin, destination):
        xy = []
        for point in control:
            distance, bearing = distance_and_bearing(origin[0], point)
            angle = math.radians(bearing or 0)
            xy.append((distance * math.sin(angle), distance * math.cos(angle)))
        centers.append(tuple(sum(p[i] for p in xy) / len(xy) for i in (0, 1)))
    dx, dy = (centers[1][i] - centers[0][i] for i in (0, 1))
    if math.hypot(dx, dy) < 1e-8:
        result["leg_type_status"] = "zero_length_leg"
        return result
    axis = math.degrees(math.atan2(dx, dy)) % 360
    result["leg_axis_deg"] = axis
    if wind_from_deg is None:
        result["leg_type_status"] = "missing_wind"
        return result
    if type(wind_from_deg) not in (int, float) or not math.isfinite(wind_from_deg):
        result["leg_type_status"] = "invalid_wind"
        return result
    wind = wind_from_deg % 360
    angle = abs((axis - wind + 180) % 360 - 180)
    leg_type = (
        "upwind"
        if angle <= upwind_max_deg
        else "downwind"
        if angle >= downwind_min_deg
        else "reach"
    )
    result.update(
        leg_type=leg_type,
        leg_type_status="classified",
        leg_type_wind_from_deg=wind,
        leg_wind_angle_deg=angle,
    )
    return result
