from copy import deepcopy

import pytest

from sail_data.course_geometry import build_control_tracks
from sail_data.pipeline import synchronize_fleet
from sail_data.synchronization import synchronize_positions
from sail_data.wind import update_upwind_wind


def observation(t, lat, lon, *, boat="a", source=2, leg=0):
    return dict(
        race_id="race",
        route_id="route",
        competitor_id=boat,
        timestamp_ms=t,
        timestamp_unix_ms=str(t),
        source_record=source,
        latitude_clean=lat,
        longitude_clean=lon,
        latitude=str(lat),
        longitude=str(lon),
        segment_id=0,
        leg_status="assigned",
        leg_index=leg,
        leg_start_timestamp_ms=-1000 + leg * 4000,
        leg_end_timestamp_ms=4000 + leg * 4000,
        leg_elapsed_s=(t + 1000) / 1000,
        seconds_from_start=t / 1000,
        gps_position_quality="observed",
        gps_position_reference_records=[source],
        gps_course_deg=123,
        gps_speed_mps=99,
        gps_uses_reconstructed_positions=False,
        geometry_status="available",
        leg_progress=0.9,
        speed_kmh="9",
    )


def test_interpolation_recomputes_kinematics_preserves_observations_and_provenance():
    raw = [observation(0, 0, 0), observation(3000, 0, 0.00003, source=3)]
    original = deepcopy(raw)
    rows, report = synchronize_positions(raw[::-1])
    assert raw == original
    assert [r["timestamp_ms"] for r in rows] == [0, 1000, 2000, 3000]
    assert [r["longitude_clean"] for r in rows] == pytest.approx(
        [0, 0.00001, 0.00002, 0.00003]
    )
    assert rows[0]["longitude"] == "0"
    assert rows[-1]["longitude_clean"] == raw[-1]["longitude_clean"]
    assert rows[1]["source_record"] is rows[1]["speed_kmh"] is None
    assert rows[1]["sync_source_records"] == [2, 3]
    assert rows[1]["sync_anchor_timestamps_ms"] == [0, 3000]
    assert rows[1]["sync_anchor_gap_ms"] == 3000
    assert rows[1]["sync_position_uses_future_data"]
    assert not rows[-1]["sync_kinematics_uses_future_data"]
    assert rows[-1]["sync_kinematics_available_at_ms"] == 3000
    assert rows[-1]["sync_original_gps_course_deg"] == 123
    assert rows[-1]["sync_original_gps_speed_mps"] == 99
    assert all(r["gps_course_deg"] == pytest.approx(90) for r in rows[1:])
    assert all(r["gps_speed_mps"] == pytest.approx(1.1119508) for r in rows[1:])
    assert all(r["gps_uses_reconstructed_positions"] is False for r in rows[1:])
    assert rows[0]["gps_course_deg"] is None
    assert all(r["geometry_status"] is None and r["leg_progress"] is None for r in rows)
    assert report["counts"]["interpolated"] == 2
    assert report["counts"]["kinematics_available"] == 3


def test_asynchronous_boats_share_times_and_interpolated_courses_can_estimate_wind():
    raw = [
        observation(0, 0, 0),
        observation(3000, 0.00003, -0.00003, source=3),
        observation(1000, 0, 0, boat="b", source=4),
        observation(4000, 0.00003, 0.00003, boat="b", source=5),
    ]
    rows, _ = synchronize_positions(raw)
    snapshot = [r for r in rows if r["timestamp_ms"] == 2000]
    result = update_upwind_wind(snapshot, comparison_group="fleet", upwind_axis_deg=0)
    assert result["source"] == "estimated_tack_bisector"
    assert result["used_boats"] == 2
    assert min(result["wind_from_deg"], 360 - result["wind_from_deg"]) < 1e-6
    assert all(
        t["members"][0]["sync_kinematics_uses_future_data"] for t in result["tacks"]
    )
    assert result["tacks"][0]["members"][0]["sync_kinematic_source_records"] == [2, 3]


def test_control_passing_keeps_original_positions_but_does_not_cut_the_turn():
    raw = [
        observation(0, 0, 0),
        observation(3000, 0.001, 0.001, source=3, leg=1),
        observation(6000, 0.002, 0.001, source=4, leg=1),
    ]
    rows, report = synchronize_positions(raw)
    assert all(r["sync_missing_reason"] == "control_passing" for r in rows[1:3])
    assert all(r["latitude_clean"] is None for r in rows[1:3])
    assert rows[3]["latitude_clean"] == 0.001
    assert rows[3]["gps_course_deg"] is None
    assert rows[4]["gps_course_deg"] == pytest.approx(0)
    assert report["missing_reasons"]["control_passing"] == 2


def test_adjacent_exact_samples_on_different_legs_do_not_generate_a_turn_heading():
    rows, _ = synchronize_positions(
        [observation(0, 0, 0), observation(1000, 0.01, 0, source=3, leg=1)]
    )
    assert rows[1]["sync_position_status"] == "observed"
    assert not rows[1]["interval_usable"]


@pytest.mark.parametrize("gap,expected", [(10000, "interpolated"), (11000, "missing")])
def test_gap_limit_applies_to_total_anchor_separation(gap, expected):
    rows, _ = synchronize_positions(
        [observation(0, 0, 0), observation(gap, 0.01, 0, source=3)]
    )
    assert rows[1]["sync_position_status"] == expected
    if expected == "missing":
        assert rows[1]["sync_missing_reason"] == "gap_over_limit"
        assert not rows[-1]["interval_usable"]


def test_invalid_observation_cannot_be_skipped_to_find_more_distant_anchors():
    rows, _ = synchronize_positions(
        [
            observation(0, 0, 0),
            observation(2000, None, 0, source=3),
            observation(4000, 0.01, 0, source=4),
            observation(6000, 0.02, 0, source=5),
        ]
    )
    assert [r["sync_position_status"] for r in rows[:5]] == [
        "observed",
        "missing",
        "missing",
        "missing",
        "observed",
    ]
    assert not rows[4]["interval_usable"]
    assert rows[5]["interval_usable"]


def test_grid_is_shared_utc_and_does_not_round_or_extrapolate_off_grid_observations():
    rows, report = synchronize_positions(
        [observation(200, 0, 0), observation(3200, 0, 0.00003, source=3)]
    )
    assert [r["timestamp_ms"] for r in rows] == [1000, 2000, 3000]
    assert rows[0]["longitude_clean"] == pytest.approx(0.000008)
    assert rows[0]["timestamp_utc_normalized"] == "1970-01-01T00:00:01.000Z"
    assert report["counts"]["off_grid_input_rows"] == 2


def test_antimeridian_and_stationary_positions():
    rows, _ = synchronize_positions(
        [observation(0, 0, 179.999), observation(2000, 0, -179.999, source=3)]
    )
    assert abs(rows[1]["longitude_clean"]) == 180
    assert rows[1]["gps_course_deg"] == pytest.approx(90)
    rows, _ = synchronize_positions(
        [observation(0, 0, 0), observation(2000, 0, 0, source=3)]
    )
    assert rows[1]["gps_speed_mps"] == 0
    assert rows[1]["gps_course_deg"] is None


def test_repaired_gps_anchors_remain_excluded_from_wind_despite_temporal_interpolation():
    raw = [observation(0, 0, 0), observation(3000, 0.00003, 0.00003, source=3)]
    raw[0].update(
        gps_position_quality="interpolated_isolated_spike",
        gps_position_reference_records=[6, 7],
    )
    rows, _ = synchronize_positions(raw)
    assert rows[1]["gps_uses_reconstructed_positions"]
    assert rows[1]["gps_position_reference_records"] == [3, 6, 7]
    wind = update_upwind_wind([rows[1]], comparison_group="fleet", upwind_axis_deg=0)
    assert wind["used_boats"] == 0
    assert wind["excluded_counts"] == {"reconstructed_or_unknown_positions": 1}


def test_synchronization_rejects_duplicate_keys_even_when_identical():
    row = observation(0, 0, 0)
    for other in (dict(row), {**row, "longitude_clean": 1}):
        with pytest.raises(ValueError, match="Duplicate"):
            synchronize_positions([row, other])


@pytest.mark.parametrize(
    "changes", [{"race_id": "other"}, {"route_id": "other"}, {"timestamp_ms": 1.5}]
)
def test_invalid_context_is_rejected(changes):
    with pytest.raises(ValueError):
        synchronize_positions(
            [observation(0, 0, 0), {**observation(3000, 0, 0, source=3), **changes}]
        )


def test_segment_boundary_and_empty_input():
    rows, _ = synchronize_positions(
        [
            observation(0, 0, 0),
            {**observation(2000, 0.01, 0, source=3), "segment_id": 1},
        ]
    )
    assert rows[1]["sync_missing_reason"] == "segment_boundary"
    assert synchronize_positions([])[0] == []


def test_unassigned_legs_leave_missing_seconds_without_extrapolating_positions():
    raw = [observation(0, 0, 0), observation(3000, 0, 0.001, source=3)]
    for row in raw:
        row.update(leg_status="after_last_control", leg_index=None)
    rows, report = synchronize_positions(raw)
    assert report["missing_reasons"] == {"unassigned_leg": 2}
    assert (
        rows[0]["sync_position_status"]
        == rows[-1]["sync_position_status"]
        == "observed"
    )
    assert all(r["gps_course_deg"] is None for r in rows)


@pytest.mark.parametrize("value", [0, -1, True, 1.5])
def test_invalid_gap_parameter_is_rejected(value):
    with pytest.raises(ValueError, match="max_gap_ms"):
        synchronize_positions([], max_gap_ms=value)


def test_source_ids_cannot_be_reused_across_boats():
    with pytest.raises(ValueError, match="unique original"):
        synchronize_positions([observation(0, 0, 0), observation(1000, 0, 0, boat="b")])


def test_pipeline_recomputes_shared_geometry_at_synchronized_time():
    raw = [observation(0, 0, 0), observation(3000, 0, 0.00003, source=3)]
    route = [
        dict(
            race_id="race",
            route_id="route",
            sequence=str(i),
            control_id=str(i),
            positioned_item_ids=str(i),
        )
        for i in (0, 1)
    ]
    positions = [
        dict(
            race_id="race",
            positioned_item_id=str(i),
            timestamp_unix_ms=str(t),
            latitude="0",
            longitude=str(lon),
            source_record=ref,
        )
        for i, t, lon, ref in [(0, 0, 0, 2), (1, 0, 0.01, 3), (1, 1000, 0.02, 4)]
    ]
    rows, _ = synchronize_fleet(
        raw, route, build_control_tracks(positions, "race"), race_start_ms=0
    )
    assert rows[1]["geometry_destination_source_records"] == [4]
    assert rows[1]["leg_progress"] == pytest.approx(0.00001 / 0.02)
    assert rows[1]["geometry_origin_source"] == "reported_at_start"
