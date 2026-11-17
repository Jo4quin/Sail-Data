import math
from copy import deepcopy

import pytest

from sail_data.cleaning import prepare_trajectory
from sail_data.gps import EARTH_RADIUS_M, distance_and_bearing, review_gps
from sail_data.pipeline import process_race


def track(count=61, spike=None):
    rows = []
    for i in range(count):
        north = 400 if i == spike else 0
        rows.append(
            dict(
                race_id="r",
                competitor_id="b",
                source_record=i + 2,
                timestamp_unix_ms=str(i * 1000),
                speed_kmh="7.2",
                latitude=str(math.degrees(north / EARTH_RADIUS_M)),
                longitude=str(math.degrees(2 * i / EARTH_RADIUS_M)),
            )
        )
    return prepare_trajectory(rows)["rows"]


def test_distance_bearing_stationary_and_antimeridian():
    d, bearing = distance_and_bearing((0, 0), (0, 1))
    assert d == pytest.approx(111195.0802335)
    assert bearing == 90
    assert distance_and_bearing((0, 1), (0, 0))[1] == 270
    assert distance_and_bearing((1, 2), (1, 2)) == (0, None)
    d, bearing = distance_and_bearing((0, 179.9999), (0, -179.9999))
    assert d == pytest.approx(22.239, rel=1e-4)
    assert bearing == 90


def test_isolated_return_spike_is_repaired_and_both_intervals_recomputed():
    rows = track(spike=30)
    original = deepcopy(rows)
    result = review_gps(rows)
    assert rows == original
    target = result[30]
    assert target["gps_review_status"] == "isolated_return_spike"
    assert target["gps_speed_kmh_raw"] > 1400
    assert target["latitude_clean"] == pytest.approx(0)
    assert target["gps_position_reference_records"] == [31, 33]
    assert target["gps_position_quality"] == "interpolated_isolated_spike"
    assert target["gps_return_ratio"] < 0.01
    for i in (30, 31):
        assert result[i]["gps_speed_kmh"] == pytest.approx(7.2)
        assert result[i]["speed_suspect"]
    assert sum(r["gps_uses_reconstructed_positions"] for r in result) == 2
    assert (
        sum(r["gps_position_quality"] == "interpolated_isolated_spike" for r in result)
        == 1
    )


def test_fast_forward_surf_and_reported_acceleration_are_preserved():
    rows = track()
    for i in range(30, len(rows)):
        rows[i]["longitude"] = str(math.degrees((2 * i + 100) / EARTH_RADIUS_M))
    rows[30]["speed_kmh_parsed"] = 367.2
    rows[30]["speed_kmh"] = "367.2"
    result = review_gps(rows)
    assert result[30]["gps_candidate"]
    assert result[30]["gps_speed_kmh_raw"] == pytest.approx(367.2)
    assert not any(r["speed_suspect"] for r in result)
    assert all(r["gps_position_quality"] == "observed" for r in result)


def test_reported_speed_can_be_wrong_without_a_coordinate_spike():
    rows = track()
    rows[30].update(speed_kmh="1243.8", speed_kmh_parsed=1243.8)
    result = review_gps(rows)
    assert result[30]["gps_candidate"]
    assert result[30]["gps_reported_minus_derived_kmh"] == pytest.approx(1236.6)
    assert not any(r["speed_suspect"] for r in result)
    assert result[30]["speed_kmh"] == "1243.8"


def test_real_turn_with_ordinary_speed_is_not_corrected():
    rows = track()
    for i in range(30, len(rows)):
        rows[i]["longitude"] = str(math.degrees((120 - 2 * i) / EARTH_RADIUS_M))
    result = review_gps(rows)
    assert not any(r["speed_suspect"] for r in result)
    assert all(r["gps_position_quality"] == "observed" for r in result)


@pytest.mark.parametrize("bad", ["", "NaN", "91"])
def test_invalid_coordinate_breaks_gps_features_and_is_not_a_repair_anchor(bad):
    rows = track(spike=30)
    rows[29]["latitude"] = bad
    result = review_gps(rows)
    assert result[29]["gps_coordinate_status"] == "missing_or_invalid"
    assert result[29]["gps_speed_kmh_raw"] is None
    assert result[30]["gps_speed_kmh_raw"] is None
    assert result[30]["gps_position_quality"] == "observed"


def test_long_gap_and_missing_context_are_not_bridged():
    rows = track(spike=30)
    for row in rows[30:]:
        row["timestamp_ms"] += 10000
    result = review_gps(rows)
    assert result[30]["gps_speed_kmh_raw"] is None
    assert not any(r["speed_suspect"] for r in result)
    short = review_gps(track(count=10, spike=5))
    assert not any(r["speed_suspect"] for r in short)
    assert all(r["gps_position_quality"] == "observed" for r in short)


def test_multiple_noisy_points_do_not_trigger_chained_repairs():
    rows = track(spike=30)
    rows[31]["latitude"] = rows[30]["latitude"]
    result = review_gps(rows)
    assert not any(r["speed_suspect"] for r in result)


def test_known_control_transition_prevents_automatic_position_repair():
    rows = track(spike=30)
    for i, row in enumerate(rows):
        row.update(route_id="course", leg_index=0 if i < 31 else 1)
    result = review_gps(rows)
    assert result[30]["gps_review_status"] == "control_transition_context"
    assert not any(r["speed_suspect"] for r in result)


def test_stationary_track_and_first_point_have_no_invented_bearing():
    rows = track()
    for row in rows:
        row["longitude"] = "0"
    result = review_gps(rows)
    assert result[0]["gps_speed_kmh"] is None
    assert result[1]["gps_speed_kmh"] == 0
    assert all(r["gps_course_deg"] is None for r in result)
    assert not any(r["speed_suspect"] for r in result)


def test_group_and_time_validation():
    rows = track()
    with pytest.raises(ValueError, match="increasing"):
        review_gps(rows[::-1])
    rows[10]["competitor_id"] = "other"
    with pytest.raises(ValueError, match="one race/boat"):
        review_gps(rows)
    with pytest.raises(ValueError, match="parameters"):
        review_gps([], percentile=1)
    assert review_gps([]) == []


def test_pipeline_corrects_coordinates_then_uses_gps_speed_for_affected_intervals():
    rows = track(spike=30)
    # The pipeline consumes original columns, not previously enriched rows.
    raw = [
        {
            k: r[k]
            for k in (
                "race_id",
                "competitor_id",
                "source_record",
                "timestamp_unix_ms",
                "latitude",
                "longitude",
                "speed_kmh",
            )
        }
        for r in rows
    ]
    race = dict(race_id="r", route_id="route", race_start_utc="1970-01-01T00:00:00Z")
    route = [
        dict(
            race_id="r",
            route_id="route",
            sequence=str(i),
            control_id=c,
            source_record=i + 2,
        )
        for i, c in enumerate(["start", "finish"])
    ]
    kept, _, report = process_race(raw, race, route, [])
    for i in (30, 31):
        assert kept[i]["speed_quality"] == "gps_recomputed"
        assert kept[i]["speed_kmh_clean"] == pytest.approx(7.2)
        assert kept[i]["speed_reference_records"] == [31, 33]
        assert kept[i]["speed_uses_future_data"]
    assert kept[30]["latitude"] != "0.0"
    assert kept[30]["latitude_clean"] == 0
    assert report["counts"]["gps_positions_reconstructed"] == 1
    assert report["counts"]["suspect_rows"] == 2
