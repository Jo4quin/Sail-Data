from copy import deepcopy
from math import sqrt

import pytest

from sail_data.course_geometry import add_course_features, build_control_tracks


def inputs(origin=((0, 0),), destination=((0, 0.01),), boat=(0.001, 0.005)):
    route, positions = [], []
    for sequence, points in enumerate((origin, destination)):
        ids = [f"{sequence}-{i}" for i in range(len(points))]
        route.append(
            dict(
                race_id="r",
                route_id="route",
                sequence=str(sequence),
                control_id=f"c{sequence}",
                positioned_item_ids=" | ".join(ids),
            )
        )
        for item, (lat, lon) in zip(ids, points):
            positions.append(
                dict(
                    race_id="r",
                    positioned_item_id=item,
                    control_id="shared-other-control",
                    timestamp_unix_ms="0",
                    latitude=str(lat),
                    longitude=str(lon),
                    source_record=len(positions) + 2,
                )
            )
    rows = [
        dict(
            race_id="r",
            route_id="route",
            leg_index=0,
            leg_status="assigned",
            timestamp_ms=1000,
            latitude_clean=boat[0],
            longitude_clean=boat[1],
            gps_position_quality="observed",
            source_record=99,
        )
    ]
    return rows, route, positions


def features(data, **kwargs):
    rows, route, positions = data
    return add_course_features(
        rows, route, build_control_tracks(positions, "r"), **kwargs
    )


def test_relative_position_and_provenance_without_mutating_inputs():
    data = inputs()
    before = deepcopy(data)
    row = features(data)[0]
    assert data == before
    assert row["geometry_status"] == "available"
    assert row["leg_length_m"] == pytest.approx(1111.9508, abs=0.001)
    assert row["leg_progress"] == pytest.approx(0.5, abs=1e-8)
    assert row["leg_lateral_ratio"] == pytest.approx(0.1, abs=1e-8)
    assert row["next_control_center_distance_ratio"] == pytest.approx(
        sqrt(0.26), abs=1e-8
    )
    assert row["next_control_distance_m"] == row["next_control_center_distance_m"]
    assert row["geometry_origin_source_records"] == [2]
    assert row["geometry_destination_source_records"] == [3]
    assert row["geometry_origin_age_s"] == 1


def test_start_line_stays_at_start_while_reported_endpoint_moves():
    data = inputs(origin=((0, 0), (0.002, 0)))
    rows, _, positions = data
    positions.append(
        {
            **positions[1],
            "timestamp_unix_ms": "1000",
            "latitude": "0.02",
            "source_record": 5,
        }
    )
    before = deepcopy(data)
    row = features(data, race_start_ms=500)[0]
    assert data == before
    assert row["geometry_origin_points"] == [(0, 0), (0.002, 0)]
    assert row["geometry_origin_reported_points"] == [(0, 0), (0.02, 0)]
    assert row["geometry_origin_source"] == "reported_at_start"
    assert row["geometry_origin_source_records"] == [2, 3]
    assert row["geometry_origin_reference_timestamp_ms"] == 500
    assert row["geometry_origin_age_s"] == 0.5
    assert row["geometry_origin_reported_age_s"] == 1
    assert row["geometry_destination_reference_timestamp_ms"] is None


def test_start_reference_does_not_use_future_or_revive_missing_start_positions():
    data = inputs(origin=((0, 0), (0.002, 0)))
    rows, _, positions = data
    rows[:] = [{**rows[0], "timestamp_ms": t} for t in (0, 2000)]
    for p in positions:
        p["timestamp_unix_ms"] = "1000"
    before, after = features(data, race_start_ms=500)
    assert before["geometry_origin_status"] == "no_prior_control_position"
    assert before["geometry_origin_reference_timestamp_ms"] is None
    assert after["geometry_origin_status"] == "no_prior_control_position"
    assert after["geometry_origin_reported_status"] == "available"
    assert after["geometry_origin_points"] == []


def test_start_reference_freshness_is_measured_at_start_not_at_boat_time():
    data = inputs()
    rows, _, positions = data
    rows[0]["timestamp_ms"] = 20000
    positions.append(
        {**positions[-1], "timestamp_unix_ms": "20000", "source_record": 4}
    )
    row = features(data, race_start_ms=1000)[0]
    assert row["geometry_status"] == "available"
    assert row["geometry_origin_age_s"] == 1
    assert row["geometry_origin_reported_status"] == "stale_control_position"
    stale = features(data, race_start_ms=11000)[0]
    assert stale["geometry_origin_status"] == "stale_control_position"


def test_later_visit_to_start_control_is_not_frozen():
    rows, route, positions = inputs()
    route.extend([{**route[0], "sequence": "2"}, {**route[1], "sequence": "3"}])
    rows[0]["leg_index"] = 2
    positions.append(
        {
            **positions[0],
            "timestamp_unix_ms": "1000",
            "longitude": "-0.01",
            "source_record": 4,
        }
    )
    row = features((rows, route, positions), race_start_ms=0)[0]
    assert row["geometry_origin_points"] == [(0, -0.01)]
    assert row["geometry_origin_reference_timestamp_ms"] is None


@pytest.mark.parametrize("value", [True, 0.5, "1000"])
def test_start_timestamp_requires_integer_milliseconds(value):
    with pytest.raises(ValueError, match="race_start_ms"):
        features(inputs(), race_start_ms=value)


@pytest.mark.parametrize(
    "data",
    [
        inputs(destination=((0, 0.02),), boat=(0.002, 0.01)),
        inputs(destination=((0.01, 0),), boat=(0.005, -0.001)),
        inputs(origin=((0, 179.995),), destination=((0, -179.995),), boat=(0.001, 180)),
    ],
)
def test_scale_rotation_and_antimeridian_keep_relative_position(data):
    row = features(data)[0]
    assert row["leg_progress"] == pytest.approx(0.5, abs=1e-7)
    assert row["leg_lateral_ratio"] == pytest.approx(0.1, abs=1e-7)


@pytest.mark.parametrize("longitude,progress", [(-0.002, -0.2), (0.012, 1.2)])
def test_progress_is_not_clipped(longitude, progress):
    row = features(inputs(boat=(0, longitude)))[0]
    assert row["leg_progress"] == pytest.approx(progress)


def test_gate_midpoints_and_distance_to_finite_segment_are_distinct():
    row = features(
        inputs(
            origin=((0, -0.001), (0, 0.001)),
            destination=((0.01, -0.002), (0.01, 0.002)),
            boat=(0.01, 0.001),
        )
    )[0]
    assert row["leg_progress"] == pytest.approx(1, abs=1e-7)
    assert row["leg_lateral_ratio"] == pytest.approx(-0.1, abs=1e-7)
    assert row["next_control_distance_m"] < 0.001
    assert row["next_control_center_distance_m"] > 100
    assert len(row["geometry_destination_points"]) == 2
    # Beyond the endpoint, distance is to that endpoint, not the infinite line.
    outside = features(
        inputs(destination=((0.01, -0.002), (0.01, 0.002)), boat=(0.01, 0.003))
    )[0]
    assert outside["next_control_distance_m"] == pytest.approx(111.195, abs=0.001)


def test_moving_mark_uses_past_snapshot_not_future_and_enforces_age_boundary():
    data = inputs(boat=(0, 0.005))
    rows, _, positions = data
    positions.append(
        {
            **positions[-1],
            "timestamp_unix_ms": "10000",
            "longitude": "0.02",
            "source_record": 4,
        }
    )
    rows[:] = [{**rows[0], "timestamp_ms": t} for t in (5000, 10000, 10001)]
    first, exact, stale = features(data)
    assert first["leg_progress"] == pytest.approx(0.5)
    assert exact["leg_progress"] == pytest.approx(0.25)
    assert exact["geometry_origin_age_s"] == 10
    assert exact["geometry_destination_age_s"] == 0
    assert stale["geometry_origin_status"] == "stale_control_position"
    assert stale["leg_progress"] is None


def test_conflicting_duplicates_are_not_resolved_using_order_or_older_points():
    rows, route, positions = inputs()
    positions += [
        {**positions[-1], "timestamp_unix_ms": "1000", "source_record": 4},
        {
            **positions[-1],
            "timestamp_unix_ms": "1000",
            "longitude": "0.02",
            "source_record": 5,
        },
    ]
    tracks = build_control_tracks(list(reversed(positions)), "r")
    row = add_course_features(rows, route, tracks)[0]
    assert tracks["counts"]["conflicting_control_positions_keys"] == 1
    assert row["geometry_destination_status"] == "conflicting_control_positions"
    assert row["geometry_destination_source_records"] == [4, 5]
    assert row["leg_progress"] is None


def test_identical_duplicates_keep_both_references():
    data = inputs()
    data[2].append({**data[2][-1], "source_record": 4})
    row = features(data)[0]
    assert row["geometry_status"] == "available"
    assert row["geometry_destination_source_records"] == [3, 4]


@pytest.mark.parametrize(
    "change,status",
    [
        ({"latitude": "nan"}, "invalid_control_position"),
        ({"latitude": "91"}, "invalid_control_position"),
        ({"timestamp_unix_ms": "2000"}, "no_prior_control_position"),
    ],
)
def test_unusable_control_does_not_generate_fake_features(change, status):
    data = inputs()
    data[2][-1].update(change)
    row = features(data)[0]
    assert row["geometry_destination_status"] == status
    assert row["next_control_distance_m"] is None


def test_missing_half_gate_does_not_turn_it_into_a_buoy():
    data = inputs(destination=((0, 0.01), (0.001, 0.01)))
    data[2].pop()
    row = features(data)[0]
    assert row["geometry_destination_status"] == "no_prior_control_position"
    assert row["geometry_destination_points"] == []
    assert row["leg_length_m"] is None


def test_repeated_control_uses_route_sequence_and_direction():
    rows, route, positions = inputs(boat=(0, 0.002))
    route.append({**route[0], "sequence": "2"})
    rows[0]["leg_index"] = 1
    row = features((rows, route, positions))[0]
    assert row["leg_progress"] == pytest.approx(0.8)
    assert row["geometry_origin_source_records"] == [3]
    assert row["geometry_destination_source_records"] == [2]


def test_no_leg_invalid_boat_and_zero_length_are_explicit():
    data = inputs()
    data[0][0]["leg_status"] = "missing_passings"
    assert features(data)[0]["geometry_status"] == "no_assigned_leg"
    assert (
        features(inputs(boat=(None, 0)))[0]["geometry_status"]
        == "invalid_boat_position"
    )
    assert (
        features(inputs(destination=((0, 0),)))[0]["geometry_status"]
        == "zero_length_leg"
    )


def test_corrected_coordinates_and_quality_are_used():
    data = inputs()
    data[0][0].update(
        latitude=45, longitude=30, gps_position_quality="interpolated_isolated_spike"
    )
    row = features(data)[0]
    assert row["leg_progress"] == pytest.approx(0.5, abs=1e-8)
    assert row["geometry_uses_reconstructed_position"]


def test_wrong_race_invalid_timestamps_and_parameter_fail_explicitly():
    rows, route, positions = inputs()
    with pytest.raises(ValueError, match="nonnegative"):
        features((rows, route, positions), max_control_age_ms=-1)
    with pytest.raises(ValueError, match="one race"):
        build_control_tracks(positions, "other")
    positions[0]["timestamp_unix_ms"] = "1.5"
    with pytest.raises(ValueError, match="timestamp"):
        build_control_tracks(positions, "r")
