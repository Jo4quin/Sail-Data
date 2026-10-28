from copy import deepcopy

import pytest

from sail_data.cleaning import (
    flag_fleet_speeds,
    prepare_trajectory,
    reconstruct_speeds,
)


def trajectory(times, speeds, **identity):
    return [
        {
            "race_id": "race",
            "competitor_id": "boat",
            "route_id": "route",
            "leg_index": 0,
            **identity,
            "source_record": i + 2,
            "timestamp_unix_ms": str(t),
            "speed_kmh": v,
        }
        for i, (t, v) in enumerate(zip(times, speeds, strict=True))
    ]


def test_sort_segments_and_input_preservation():
    original = trajectory([15_001, 0, 5000], ["9", "10", "11"])
    before = deepcopy(original)
    prepared = prepare_trajectory(original)
    rows = prepared["rows"]
    assert original == before
    assert [r["source_record"] for r in rows] == [3, 4, 2]
    assert [r["delta_t_ms"] for r in rows] == [None, 5000, 10_001]
    assert [r["segment_id"] for r in rows] == [0, 0, 1]
    assert [r["interval_usable"] for r in rows] == [False, True, False]


@pytest.mark.parametrize("gap,excluded", [(72_000_000, False), (72_000_001, True)])
def test_exclusion_is_strictly_over_20_hours(gap, excluded):
    result = prepare_trajectory(trajectory([gap, 0], ["1", "2"]))
    assert bool(result["exclusion_reason"]) == excluded
    assert len(result["rows"]) == 2  # Even excluded source rows remain available.
    assert result["max_gap_ms"] == gap


def test_refuse_mixed_boats_duplicates_and_invalid_time():
    for records in [
        trajectory([0, 0], ["1", "2"]),
        trajectory([0, "bad"], ["1", "2"]),
        trajectory([0], ["1"]) + trajectory([1], ["2"], competitor_id="other"),
    ]:
        with pytest.raises(ValueError):
            prepare_trajectory(records)


def test_parse_missing_and_invalid_speeds_without_changing_source():
    rows = prepare_trajectory(
        trajectory(range(6), ["", None, "NaN", "inf", "-1", "0"])
    )["rows"]
    assert [r["speed_input_issue"] for r in rows] == [
        "missing",
        "missing",
        "invalid",
        "invalid",
        "invalid",
        None,
    ]
    assert [r["speed_kmh_parsed"] for r in rows] == [None] * 5 + [0]


def test_median_detector_exact_threshold_and_race_isolation():
    rows = []
    for race, speeds in [("a", [10, 12, 18, 100, 12]), ("b", [1, 1, 1])]:
        for i, speed in enumerate(speeds):
            rows += prepare_trajectory(
                trajectory([0], [str(speed)], race_id=race, competitor_id=str(i))
            )["rows"]
    before = deepcopy(rows)
    result = flag_fleet_speeds(rows)
    assert rows == before
    assert [r["speed_suspect"] for r in result] == [
        False,
        False,
        False,
        True,
        False,
        False,
        False,
        False,
    ]
    assert result[0]["fleet_limit_kmh"] == 18
    assert result[-1]["fleet_limit_kmh"] == 1.5
    assert result[3]["speed_input_issue"] == "suspect"


def test_detector_does_not_invent_synchronization_or_reference_at_zero():
    rows = []
    for i, (time, speed) in enumerate([(0, 0), (0, 0), (0, 1), (1000, 100)]):
        rows += prepare_trajectory(
            trajectory([time], [str(speed)], competitor_id=str(i))
        )["rows"]
    result = flag_fleet_speeds(rows)
    assert [r["speed_detector_status"] for r in result] == ["zero_median"] * 3 + [
        "insufficient_boats"
    ]
    assert not any(r["speed_suspect"] for r in result)
    with pytest.raises(ValueError, match="Duplicate"):
        flag_fleet_speeds(rows + [rows[0]])


def test_exact_percentage_boundary_is_not_an_outlier_due_to_float_rounding():
    rows = []
    for i, speed in enumerate(["0.6", "0.6", "0.9"]):
        rows += prepare_trajectory(trajectory([0], [speed], competitor_id=str(i)))[
            "rows"
        ]
    assert not any(row["speed_suspect"] for row in flag_fleet_speeds(rows))


def test_detector_compares_only_same_leg_and_route_even_when_controls_repeat():
    rows = []
    for route, leg, speeds in [
        ("route", 0, [2, 2, 4]),
        ("route", 2, [10, 10, 10]),
        ("other_route", 0, [20, 20, 20]),
    ]:
        for i, speed in enumerate(speeds):
            rows += prepare_trajectory(
                trajectory(
                    [0],
                    [str(speed)],
                    route_id=route,
                    leg_index=leg,
                    competitor_id=f"{route}-{leg}-{i}",
                    control_id="same_mark_visited_again",
                )
            )["rows"]
    result = flag_fleet_speeds(rows)
    assert [r["fleet_median_kmh"] for r in result] == [2] * 3 + [10] * 3 + [20] * 3
    assert [r["speed_suspect"] for r in result] == [False, False, True] + [False] * 6
    assert all(r["fleet_boats"] == 3 for r in result)


@pytest.mark.parametrize("leg", [None, -1, "0", True])
def test_unknown_leg_cannot_be_used_as_a_shared_comparison_group(leg):
    rows = []
    for i, speed in enumerate(["1", "1", "100"]):
        rows += prepare_trajectory(
            trajectory(
                [0],
                [speed],
                competitor_id=str(i),
                leg_index=leg,
            )
        )["rows"]
    result = flag_fleet_speeds(rows)
    assert all(r["speed_detector_status"] == "unknown_leg" for r in result)
    assert all(r["fleet_limit_kmh"] is None and not r["speed_suspect"] for r in result)


def test_missing_route_or_leg_is_not_evaluated_and_reflagging_resets_suspicion():
    rows = []
    for i, speed in enumerate(["1", "1", "100"]):
        rows += prepare_trajectory(trajectory([0], [speed], competitor_id=str(i)))[
            "rows"
        ]
    result = flag_fleet_speeds(rows)
    assert result[-1]["speed_suspect"]
    for row in result:
        row.pop("leg_index")
    without_leg = flag_fleet_speeds(result)
    assert without_leg[-1]["speed_input_issue"] is None
    for row in rows:
        row.pop("route_id")
    assert all(
        r["speed_detector_status"] == "unknown_leg" for r in flag_fleet_speeds(rows)
    )


@pytest.mark.parametrize(
    "span,quality,value",
    [
        (5000, "linear", 14),
        (10_000, "linear_extended", 12),
        (10_001, "unavailable_gap", None),
    ],
)
def test_time_weighted_interpolation_limits(span, quality, value):
    rows = prepare_trajectory(trajectory([0, 2000, span], ["10", "", "20"]))["rows"]
    before = deepcopy(rows)
    result = reconstruct_speeds(rows)
    assert rows == before
    assert result[1]["speed_kmh_clean"] == value
    assert result[1]["speed_quality"] == quality
    assert result[1]["speed_uses_future_data"] == (value is not None)
    assert result[1]["speed_reference_records"] == ([2, 4] if value is not None else [])


def test_consecutive_suspects_use_only_original_valid_anchors():
    rows = prepare_trajectory(
        trajectory([0, 1000, 2000, 4000], ["10", "99", "88", "18"])
    )["rows"]
    rows[1]["speed_suspect"] = rows[2]["speed_suspect"] = True
    result = reconstruct_speeds(rows)
    assert [r["speed_kmh_clean"] for r in result] == [10, 12, 14, 18]
    assert result[1]["speed_kmh"] == "99"
    assert result[2]["speed_reference_records"] == [2, 5]


def test_edges_have_bounded_nearest_fill_without_chaining():
    rows = prepare_trajectory(
        trajectory([0, 5000, 15_000, 20_000, 25_000, 25_001], ["", "", "7", "", "", ""])
    )["rows"]
    result = reconstruct_speeds(rows)
    assert [r["speed_kmh_clean"] for r in result] == [None, 7, 7, 7, 7, None]
    assert result[1]["speed_quality"] == "nearest_edge_extended"
    assert result[1]["speed_uses_future_data"]
    assert not result[3]["speed_uses_future_data"]
    assert result[-2]["speed_reference_records"] == [4]


def test_no_anchors_remain_explicit_missing_and_no_rows_are_invented():
    rows = prepare_trajectory(trajectory([0, 3000], ["", ""]))["rows"]
    result = reconstruct_speeds(rows)
    assert len(result) == 2
    assert all(r["speed_kmh_clean"] is None for r in result)
    assert all(r["speed_quality"] == "unavailable_no_anchor" for r in result)
    assert reconstruct_speeds([]) == []


def test_reconstruction_refuses_unordered_or_mixed_trajectories():
    rows = prepare_trajectory(trajectory([0, 1000], ["1", "2"]))["rows"]
    with pytest.raises(ValueError, match="sorted unique"):
        reconstruct_speeds(rows[::-1])
    rows[1]["competitor_id"] = "other"
    with pytest.raises(ValueError, match="single race/boat"):
        reconstruct_speeds(rows)


def test_invalid_parameters_fail():
    with pytest.raises(ValueError):
        prepare_trajectory([], max_gap_ms=0)
    with pytest.raises(ValueError):
        flag_fleet_speeds([], delta_fraction=float("nan"))
    with pytest.raises(ValueError):
        reconstruct_speeds([], normal_gap_ms=11_000)
