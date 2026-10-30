"""Normalize physical units without changing observations or filling gaps."""

from datetime import UTC, datetime, timedelta
from math import isfinite

KMH_PER_KNOT = 1.852
KMH_PER_MPS = 3.6
NORMALIZED_FIELDS = (
    "timestamp_utc_normalized",
    "delta_t_s",
    "speed_mps",
    "speed_knots",
    "gps_speed_mps",
    "gps_speed_knots",
    "course_deg_normalized",
    "course_normalization_status",
)


def normalize_units(records):
    """Copy prepared rows, preserving originals and existing quality/provenance.

    Use canonical integer Unix milliseconds and the already-treated speed.
    GPS-derived speed stays separate. Missing values stay missing, including
    the first sample's interval; zero speed is a valid observation.
    Signed finite headings wrap modulo 360, not a reason to reject a row.
    Invalid prepared timestamps/speeds indicate an upstream contract violation.
    """
    normalized = []
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    for original in records:
        row = dict(original)
        timestamp = row["timestamp_ms"]
        if type(timestamp) is not int:
            raise ValueError("timestamp_ms must be integer Unix milliseconds")
        row["timestamp_utc_normalized"] = (
            (epoch + timedelta(milliseconds=timestamp))
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
        delta = row["delta_t_ms"]
        row["delta_t_s"] = None if delta is None else delta / 1000
        for source, prefix in (
            ("speed_kmh_clean", "speed"),
            ("gps_speed_kmh", "gps_speed"),
        ):
            value = row[source]
            if value is not None and (not isfinite(value) or value < 0):
                raise ValueError(f"{source} must be finite, nonnegative or None")
            row[prefix + "_mps"] = None if value is None else value / KMH_PER_MPS
            row[prefix + "_knots"] = None if value is None else value / KMH_PER_KNOT

        raw_course = row.get("course_over_ground_deg")
        course, status = None, "missing"
        if raw_course is not None and str(raw_course).strip():
            try:
                value = float(raw_course)
                if not isfinite(value):
                    raise ValueError
                course = value % 360
                status = "observed" if 0 <= value < 360 else "wrapped"
            except (ValueError, TypeError, OverflowError):
                status = "invalid"
        row["course_deg_normalized"] = course
        row["course_normalization_status"] = status
        normalized.append(row)
    return normalized
