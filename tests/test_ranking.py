from copy import deepcopy

import pytest

from sail_data.ranking import rank_leg_snapshot


def boats(*positions):
    return [
        dict(
            race_id="race",
            route_id="route",
            leg_index=0,
            leg_status="assigned",
            timestamp_ms=1000,
            competitor_id=str(i),
            source_record=i + 2,
            latitude_clean=lat,
            longitude_clean=lon,
            geometry_status="available",
            geometry_origin_points=[[0, 0]],
            geometry_destination_points=[[0.01, 0]],
        )
        for i, (lat, lon) in enumerate(positions)
    ]


def rank(rows, leg_type="reach", **kwargs):
    return rank_leg_snapshot(
        rows, comparison_group="selected-fleet", leg_type=leg_type, **kwargs
    )


def test_reach_counts_ahead_keeps_gaps_and_does_not_mutate_or_use_boat_heading():
    rows = boats((0.002, 0), (0.005, 0), (0.003, 0))
    for i, row in enumerate(rows):
        row["course_deg_normalized"] = i * 90
    before = deepcopy(rows)
    result = rank(rows)
    assert rows == before
    assert [r["leg_rank"] for r in result] == [3, 1, 2]
    assert result[0]["rank_gap_to_leader_m"] == pytest.approx(333.585, abs=0.01)
    assert result[0]["rank_gap_to_next_ahead_m"] == pytest.approx(111.195, abs=0.01)
    assert result[1]["rank_gap_to_next_ahead_m"] is None
    assert result[0]["source_record"] == 2
    assert result[0]["rank_compared_boats"] == result[0]["rank_snapshot_boats"] == 3
    permuted = rank(list(reversed(rows)))
    assert {r["competitor_id"]: r["leg_rank"] for r in permuted} == {
        "0": 3,
        "1": 1,
        "2": 2,
    }


def test_upwind_uses_shared_wind_from_bearing_instead_of_course_axis():
    rows = boats((0.003, 0.004), (0.004, 0))
    assert [r["leg_rank"] for r in rank(rows)] == [2, 1]
    assert [r["leg_rank"] for r in rank(rows, "upwind", wind_from_deg=90)] == [1, 2]
    north = rank(rows, "upwind", wind_from_deg=360)
    assert [r["leg_rank"] for r in north] == [2, 1]
    assert north[0]["rank_wind_from_deg"] == 0
    assert rank(rows, "upwind", wind_from_deg=-270) == rank(
        rows, "upwind", wind_from_deg=90
    )


def test_missing_wind_does_not_silently_use_the_course_axis():
    result = rank(boats((0.003, 0), (0.004, 0)), "upwind")
    assert all(
        r["leg_rank"] is None and r["rank_status"] == "missing_wind" for r in result
    )
    assert all(r["rank_compared_boats"] == 0 for r in result)


def test_downwind_orders_distance_not_projected_progress():
    rows = boats((0.006, 0.01), (0.005, 0))
    assert [r["leg_rank"] for r in rank(rows)] == [1, 2]
    result = rank(rows, "downwind")
    assert [r["leg_rank"] for r in result] == [2, 1]
    assert result[1]["rank_score_m"] == pytest.approx(-555.9754, abs=0.001)
    assert result[0]["rank_gap_to_leader_m"] > 600


def test_downwind_gate_is_a_finite_segment_not_its_midpoint_or_infinite_line():
    rows = boats((0.009, 0.001), (0.008, 0), (0.009, 0.01))
    for row in rows:
        row["geometry_destination_points"] = [[0.01, -0.002], [0.01, 0.002]]
    result = rank(rows, "downwind")
    assert [r["leg_rank"] for r in result] == [1, 2, 3]
    assert result[0]["rank_score_m"] == pytest.approx(-111.195, abs=0.01)
    assert result[2]["rank_gap_to_leader_m"] > 700


def test_exact_ties_use_competition_ranks_without_competitor_id_tiebreaker():
    result = rank(boats((0.005, 0), (0.005, 0), (0.003, 0)))
    assert [r["leg_rank"] for r in result] == [1, 1, 3]
    assert result[0]["rank_gap_to_leader_m"] == result[1]["rank_gap_to_leader_m"] == 0
    assert result[2]["rank_gap_to_next_ahead_m"] == pytest.approx(222.390, abs=0.01)


@pytest.mark.parametrize(
    "change,status",
    [
        ({"geometry_status": "unavailable_control_geometry"}, "unavailable_geometry"),
        ({"latitude_clean": 91}, "invalid_boat_position"),
        ({"longitude_clean": float("nan")}, "invalid_boat_position"),
        ({"latitude_clean": None}, "invalid_boat_position"),
        ({"geometry_destination_points": []}, "invalid_control_geometry"),
        (
            {"geometry_destination_points": [[float("inf"), 0]]},
            "invalid_control_geometry",
        ),
    ],
)
def test_unusable_rows_are_preserved_and_population_is_explicit(change, status):
    rows = boats((0.009, 0), (0.004, 0))
    rows[0].update(change)
    first, second = rank(rows)
    assert first["leg_rank"] is None and first["rank_status"] == status
    assert second["leg_rank"] == 1
    assert second["rank_snapshot_boats"] == 2 and second["rank_compared_boats"] == 1


@pytest.mark.parametrize(
    "change",
    [
        {"race_id": "other"},
        {"route_id": "other"},
        {"leg_index": 1},
        {"timestamp_ms": 1001},
        {"leg_status": "missing_passings"},
        {"competitor_id": "0"},
        {"competitor_id": None},
        {"geometry_destination_points": [[0.02, 0]]},
    ],
)
def test_mixed_context_duplicates_and_inconsistent_references_fail(change):
    rows = boats((0.002, 0), (0.003, 0))
    rows[1].update(change)
    with pytest.raises(ValueError):
        rank(rows)


def test_empty_snapshot_and_degenerate_geometry():
    assert rank([]) == []
    rows = boats((0.002, 0))
    rows[0]["geometry_destination_points"] = [[0, 0]]
    assert rank(rows)[0]["rank_status"] == "zero_length_leg"


def test_gap_can_shrink_without_a_rank_change():
    before = rank(boats((0.002, 0), (0.003, 0)))
    after = rank(boats((0.004, 0), (0.0045, 0)))
    assert before[0]["leg_rank"] == after[0]["leg_rank"] == 2
    assert after[0]["rank_gap_to_leader_m"] == pytest.approx(
        before[0]["rank_gap_to_leader_m"] / 2
    )


def test_antimeridian_uses_geographic_projection():
    rows = boats((0, 179.995), (0, -179.999))
    for row in rows:
        row["geometry_origin_points"] = [[0, 179.99]]
        row["geometry_destination_points"] = [[0, -179.99]]
    for mode in ("reach", "downwind"):
        result = rank(rows, mode)
        assert [r["leg_rank"] for r in result] == [2, 1]
        assert 600 < result[0]["rank_gap_to_leader_m"] < 700


@pytest.mark.parametrize("value", [float("nan"), float("inf"), "north", True])
def test_invalid_wind_fails(value):
    with pytest.raises(ValueError):
        rank([], "upwind", wind_from_deg=value)


def test_unknown_type_empty_group_and_unused_wind_fail():
    with pytest.raises(ValueError):
        rank([], "unknown")
    with pytest.raises(ValueError):
        rank_leg_snapshot([], comparison_group="", leg_type="reach")
    with pytest.raises(ValueError):
        rank([], "downwind", wind_from_deg=180)
