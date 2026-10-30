from copy import deepcopy

import pytest

from sail_data.normalization import normalize_units


def sample(**changes):
    return dict(
        {
            "timestamp_ms": -1,
            "timestamp_utc": "original representation",
            "delta_t_ms": 3000,
            "speed_kmh": "1243.8",
            "speed_kmh_clean": 18.52,
            "gps_speed_kmh": 3.6,
            "course_over_ground_deg": "-1",
            "speed_quality": "gps_recomputed",
            "source_record": 25,
            "speed_reference_records": [24, 26],
            "speed_uses_future_data": True,
        },
        **changes,
    )


def test_conversion_preserves_sources_provenance_and_millisecond_precision():
    rows = [sample(), sample(timestamp_ms=1793203200123)]
    before = deepcopy(rows)
    first, second = normalize_units(rows)
    assert rows == before
    assert all(first[key] == value for key, value in before[0].items())
    assert first["timestamp_utc_normalized"] == "1969-12-31T23:59:59.999Z"
    assert second["timestamp_utc_normalized"] == "2026-10-28T16:00:00.123Z"
    assert first["delta_t_s"] == 3
    assert first["speed_knots"] == pytest.approx(10)
    assert first["speed_mps"] == pytest.approx(18.52 / 3.6)
    assert first["gps_speed_mps"] == pytest.approx(1)
    assert first["gps_speed_knots"] == pytest.approx(3.6 / 1.852)


@pytest.mark.parametrize(
    "raw,expected,status",
    [
        ("-358.9", 1.1, "wrapped"),
        ("-1", 359, "wrapped"),
        ("359", 359, "observed"),
        ("360", 0, "wrapped"),
        ("720", 0, "wrapped"),
        ("0", 0, "observed"),
        (None, None, "missing"),
        (" ", None, "missing"),
        ("NaN", None, "invalid"),
        ("inf", None, "invalid"),
        ("bad", None, "invalid"),
    ],
)
def test_courses_are_circular_and_missing_is_not_north(raw, expected, status):
    row = normalize_units([sample(course_over_ground_deg=raw)])[0]
    assert row["course_over_ground_deg"] == raw
    assert row["course_normalization_status"] == status
    if expected is None:
        assert row["course_deg_normalized"] is None
    else:
        assert row["course_deg_normalized"] == pytest.approx(expected)


def test_missing_speed_and_discontinuity_are_not_filled_or_hidden():
    rows = normalize_units(
        [
            sample(speed_kmh_clean=None, gps_speed_kmh=None, delta_t_ms=None),
            sample(speed_kmh_clean=0, gps_speed_kmh=None, delta_t_ms=11000),
        ]
    )
    assert rows[0]["speed_mps"] is None and rows[0]["delta_t_s"] is None
    assert rows[1]["speed_mps"] == rows[1]["speed_knots"] == 0
    assert rows[1]["gps_speed_mps"] is None and rows[1]["delta_t_s"] == 11


@pytest.mark.parametrize("value", [float("inf"), float("nan"), -1])
def test_invalid_prepared_speeds_fail_explicitly(value):
    with pytest.raises(ValueError, match="speed_kmh_clean"):
        normalize_units([sample(speed_kmh_clean=value)])


def test_float_timestamp_is_not_silently_rounded():
    with pytest.raises(ValueError, match="timestamp_ms"):
        normalize_units([sample(timestamp_ms=1.5)])
