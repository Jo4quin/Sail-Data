from copy import deepcopy

import pytest

from sail_data.ranking import rank_leg_snapshot, rank_upwind_snapshot
from sail_data.wind import estimate_upwind_wind, update_upwind_wind


def samples(headings):
    return [
        dict(
            race_id="r",
            route_id="route",
            leg_index=0,
            leg_status="assigned",
            timestamp_ms=10000,
            competitor_id=f"b{i:02}",
            source_record=i + 2,
            gps_course_deg=h,
            gps_speed_mps=2.0,
            interval_usable=True,
            gps_uses_reconstructed_positions=False,
            gps_position_reference_records=[i + 2],
            latitude_clean=0.001 * (i + 1),
            longitude_clean=0.001,
            geometry_status="available",
            geometry_origin_points=[[0, 0]],
            geometry_destination_points=[[0.01, 0]],
        )
        for i, h in enumerate(headings)
    ]


def estimate(rows, **kwargs):
    return estimate_upwind_wind(rows, upwind_axis_deg=0, **kwargs)


def test_balanced_bisector_wraps_north_and_is_not_weighted_by_fleet_imbalance():
    rows = samples([314, 315, 316] * 3 + [44, 45, 46])
    before = deepcopy(rows)
    result = estimate(rows)
    assert rows == before
    assert result["status"] == "estimated"
    assert result["wind_from_deg"] == pytest.approx(0)
    assert [t["boats"] for t in result["tacks"]] == [9, 3]
    assert [t["representative_course_deg"] for t in result["tacks"]] == [315, 45]
    assert result["used_boats"] == 12
    assert result["tack_separation_deg"] == 90
    assert estimate(list(reversed(rows))) == result
    assert result["tacks"][0]["members"][0]["source_record"] == 2


@pytest.mark.parametrize("rotation", [0, 90, 180, 359, -30])
def test_direction_is_bisector_not_a_copy_of_course_axis(rotation):
    rows = samples([(x + rotation) % 360 for x in [319, 320, 321, 59, 60, 61]])
    result = estimate_upwind_wind(rows, upwind_axis_deg=rotation)
    assert result["wind_from_deg"] == pytest.approx((rotation + 10) % 360)
    assert result["wind_from_deg"] != result["upwind_axis_deg"]


def test_median_trimming_preserves_observations_and_documents_outlier():
    rows = samples([314, 315, 316, 44, 45, 46, 85])
    result = estimate(rows)
    assert len(rows) == result["input_boats"] == 7
    assert result["used_boats"] == 6
    assert result["wind_from_deg"] == pytest.approx(0)
    assert result["excluded_counts"] == {"heading_outlier": 1}
    assert result["excluded"][0]["competitor_id"] == "b06"


@pytest.mark.parametrize("headings", [[315] * 8, [315] * 8 + [45] * 2, []])
def test_one_or_insufficient_tack_has_no_wind_or_axis_fallback(headings):
    result = estimate(samples(headings))
    assert result["status"] == "insufficient_tack_support"
    assert result["wind_from_deg"] is None
    assert result["used_boats"] == 0


def test_single_cloud_across_axis_is_not_misrepresented_as_two_tacks():
    result = estimate(samples([354, 355, 356, 4, 5, 6]))
    assert result["status"] == "tacks_not_separated"
    assert result["wind_from_deg"] is None


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"gps_course_deg": None}, "missing_or_invalid_course"),
        ({"gps_course_deg": float("nan")}, "missing_or_invalid_course"),
        ({"gps_speed_mps": float("inf")}, "missing_invalid_or_low_speed"),
        ({"gps_speed_mps": 0}, "missing_invalid_or_low_speed"),
        ({"gps_speed_mps": 0.49}, "missing_invalid_or_low_speed"),
        ({"interval_usable": False}, "unusable_interval"),
        (
            {"gps_uses_reconstructed_positions": True},
            "reconstructed_or_unknown_positions",
        ),
        ({"gps_course_deg": 180}, "not_a_forward_tack_course"),
        ({"gps_course_deg": 0}, "not_a_forward_tack_course"),
    ],
)
def test_unusable_measurements_do_not_contribute_or_fall_back_to_reported_course(
    change, reason
):
    rows = samples([315] * 3 + [45] * 3 + [45])
    rows[-1].update(course_deg_normalized=45, **change)
    result = estimate(rows)
    assert result["status"] == "estimated"
    assert result["used_boats"] == 6
    assert result["excluded_counts"] == {reason: 1}


def test_minimum_speed_boundary_is_inclusive_but_stationary_never_contributes():
    rows = samples([315] * 3 + [45] * 3)
    for row in rows:
        row["gps_speed_mps"] = 0.5
    assert estimate(rows)["status"] == "estimated"
    rows[0]["gps_speed_mps"] = 0
    assert estimate(rows, min_speed_mps=0)["status"] == "insufficient_tack_support"


@pytest.mark.parametrize(
    "change",
    [
        {"timestamp_ms": 11000},
        {"race_id": "x"},
        {"route_id": "x"},
        {"leg_index": 1},
        {"competitor_id": "b00"},
        {"leg_status": "missing_passings"},
    ],
)
def test_context_and_duplicates_are_rejected(change):
    rows = samples([315] * 3 + [45] * 3)
    rows[-1].update(change)
    with pytest.raises(ValueError):
        estimate(rows)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_boats_per_tack": 0},
        {"min_boats_per_tack": True},
        {"max_heading_deviation_deg": 90},
        {"max_heading_deviation_deg": float("nan")},
        {"min_speed_mps": -1},
    ],
)
def test_invalid_parameters_fail(kwargs):
    with pytest.raises(ValueError):
        estimate([], **kwargs)


def test_missing_axis_is_explicit_and_invalid_axis_fails():
    result = estimate_upwind_wind(samples([315, 45]), upwind_axis_deg=None)
    assert result["status"] == "missing_upwind_axis"
    assert result["wind_from_deg"] is None
    with pytest.raises(ValueError):
        estimate_upwind_wind([], upwind_axis_deg=float("inf"))


def test_upwind_ranking_consumes_estimated_wind_and_returns_shared_provenance():
    rows = samples([320] * 3 + [60] * 3)
    before = deepcopy(rows)
    result = rank_upwind_snapshot(rows, comparison_group="fleet")
    assert rows == before
    assert result["wind"]["wind_from_deg"] == pytest.approx(10)
    expected = rank_leg_snapshot(
        rows, comparison_group="fleet", leg_type="upwind", wind_from_deg=10
    )
    assert [r["leg_rank"] for r in result["rows"]] == [r["leg_rank"] for r in expected]
    assert all(
        r["rank_wind_source"] == "estimated_tack_bisector" for r in result["rows"]
    )
    assert all(r["rank_wind_support_boats"] == 6 for r in result["rows"])


def test_wrapper_uses_provisional_axis_without_two_tacks_and_handles_no_geometry():
    rows = samples([315] * 6)
    result = rank_upwind_snapshot(rows, comparison_group="fleet")
    assert all(r["leg_rank"] is not None for r in result["rows"])
    assert result["wind"]["source"] == "course_axis"
    assert result["wind"]["wind_from_deg"] == 0
    assert result["wind"]["snapshot_status"] == "insufficient_tack_support"
    for row in rows:
        row["geometry_status"] = "unavailable_control_geometry"
    result = rank_upwind_snapshot(rows, comparison_group="fleet")
    assert result["wind"]["status"] == "missing_upwind_axis"
    assert result["wind"]["snapshot_boats"] == 6
    assert result["wind"]["input_boats"] == 6
    assert all(r["rank_status"] == "unavailable_geometry" for r in result["rows"])


def update(headings, timestamp, previous=None, axis=150, **kwargs):
    rows = samples(headings)
    for row in rows:
        row["timestamp_ms"] = timestamp
    return update_upwind_wind(
        rows,
        comparison_group="fleet",
        upwind_axis_deg=axis,
        previous_state=previous,
        **kwargs,
    )


@pytest.mark.parametrize("boats", [1, 10])
def test_one_tack_cannot_move_calibrated_wind_even_with_many_boats(boats):
    both = update([110, 190], 1000)
    single = update([90] * boats, 6000, both["state"])
    assert single["wind_from_deg"] == 150
    assert single["source"] == "held_previous"
    assert single["used_boats"] == 0
    assert single["wind_age_s"] == 5
    assert single["snapshot_status"] == "insufficient_tack_support"
    later = update([80] * boats, 10000, single["state"])
    assert later["wind_from_deg"] == 150
    assert later["wind_age_s"] == 9
    assert later["state"]["calibration"] == both["state"]["calibration"]


def test_average_uses_circular_bisectors_once_per_timestamp_not_axis_or_held_values():
    initial = update([319], 1000, axis=0)
    assert initial["average"]["samples"] == 0
    first = update([319, 39], 2000, initial["state"], axis=0)
    assert first["average"]["wind_from_deg"] == pytest.approx(359)
    second = update([321] * 10 + [41], 3000, first["state"], axis=0)
    average = second["average"]
    assert abs((average["wind_from_deg"] + 180) % 360 - 180) < 1e-10
    assert average["samples"] == 2  # Not weighted by the number of boats.
    assert average["first_timestamp_ms"] == 2000
    assert average["last_timestamp_ms"] == 3000
    held = update([321], 9000, second["state"], axis=0)
    assert held["average"] == average
    assert first["average"]["samples"] == 1


def test_average_has_no_direction_when_bisectors_cancel_around_the_compass():
    state = None
    for i, direction in enumerate(range(0, 360, 30), 1):
        result = update(
            [(direction - 40) % 360, (direction + 40) % 360],
            i * 1000,
            state,
            axis=0,
        )
        assert result["source"] == "estimated_tack_bisector"
        state = result["state"]
    assert result["average"]["samples"] == 12
    assert result["average"]["wind_from_deg"] is None
    assert result["average"]["status"] == "ambiguous_direction"


def test_wind_requires_replay_of_state_that_does_not_contain_average_history():
    first = update([110, 190], 1000)
    del first["state"]["average"]
    with pytest.raises(ValueError, match="Replay wind"):
        update([90], 2000, first["state"])


def test_temporal_sequence_axis_bisector_hold_and_recalibration():
    initial = update([110], 1000)
    assert initial["wind_from_deg"] == 150
    assert initial["source"] == "course_axis"
    assert initial["state"]["calibration"] is None
    assert initial["used_boats"] == 0
    both = update([110, 190], 2000, initial["state"])
    assert both["wind_from_deg"] == 150
    assert both["source"] == "estimated_tack_bisector"
    assert both["used_boats"] == 2  # One boat per tack suffices.
    assert both["state"]["calibration"]["tack_offsets_deg"] == {
        "left_of_axis": -40,
        "right_of_axis": 40,
    }
    before = deepcopy(both)
    single = update([90], 62000, both["state"])
    assert both == before
    assert single["wind_from_deg"] == 150
    assert single["source"] == "held_previous"
    assert single["used_boats"] == 0
    assert single["calibration_age_s"] == 60
    assert single["wind_age_s"] == 60
    assert single["state"]["calibration"] == both["state"]["calibration"]
    both_again = update([80, 180], 63000, single["state"])
    assert both_again["source"] == "estimated_tack_bisector"
    assert both_again["wind_from_deg"] == 130
    assert both_again["calibration_age_s"] == 0
    assert both_again["state"]["calibration"]["tack_offsets_deg"]["left_of_axis"] == -50
    assert update([70], 64000, both_again["state"])["wind_from_deg"] == 130


def test_switching_between_single_tacks_does_not_update_wind():
    both = update([110, 190], 1000)
    right = update([170], 2000, both["state"])
    assert right["wind_from_deg"] == 150
    left = update([80], 3000, right["state"])
    assert left["wind_from_deg"] == 150
    assert left["wind_age_s"] == 2


def test_single_tack_crossing_north_does_not_move_wind():
    state = update([310, 30], 1000, axis=350)["state"]
    assert state["wind_from_deg"] == 350
    for timestamp, course in [(2000, 330), (3000, 350), (4000, 10)]:
        result = update([course], timestamp, state, axis=350)
        assert result["wind_from_deg"] == 350
        assert result["source"] == "held_previous"
        state = result["state"]


def test_single_tack_retains_diagnostics_without_updating_wind_and_is_order_independent():
    state = update([110, 190], 1000)["state"]
    rows = samples([89, 90, 91, 40])
    options = dict(comparison_group="fleet", upwind_axis_deg=150, previous_state=state)
    result = update_upwind_wind(rows, **options)
    assert result["wind_from_deg"] == 150
    assert result["used_boats"] == 0
    assert sum(t["boats"] for t in result["tacks"]) == 3
    assert result == update_upwind_wind(rows[::-1], **options)


def test_initial_single_tack_does_not_learn_offsets_from_provisional_axis():
    first = update([110], 1000)
    second = update([90], 2000, first["state"])
    assert second["source"] == "course_axis"
    assert second["wind_from_deg"] == 150
    assert second["state"]["calibration"] is None


def test_missing_or_ambiguous_courses_hold_previous_without_claiming_new_evidence():
    both = update([110, 190], 1000)
    for headings in ([None], [float("nan")], [145, 155]):
        held = update(headings, 6000, both["state"])
        assert held["source"] == "held_previous"
        assert held["wind_from_deg"] == 150
        assert held["used_boats"] == 0
        assert held["wind_age_s"] == 5
        assert held["calibration_age_s"] == 5
    again = update([None], 10000, held["state"])
    assert again["wind_age_s"] == 9
    assert update([90], 11000, again["state"])["wind_from_deg"] == 150


def test_tracker_keeps_gps_quality_checks():
    state = update([110, 190], 1000)["state"]
    rows = samples([90])
    rows[0].update(timestamp_ms=2000, gps_uses_reconstructed_positions=True)
    result = update_upwind_wind(
        rows, comparison_group="fleet", upwind_axis_deg=150, previous_state=state
    )
    assert result["source"] == "held_previous"
    assert result["excluded_counts"] == {"reconstructed_or_unknown_positions": 1}


def test_no_axis_is_unavailable_before_calibration_but_not_required_after_it():
    assert update([110], 1000, axis=None)["wind_from_deg"] is None
    state = update([110, 190], 1000)["state"]
    assert update([90], 2000, state, axis=None)["wind_from_deg"] == 150


@pytest.mark.parametrize("timestamp", [1000, 999])
def test_temporal_wind_rejects_same_or_earlier_timestamp(timestamp):
    state = update([110, 190], 1000)["state"]
    with pytest.raises(ValueError, match="earlier time"):
        update([90], timestamp, state)


@pytest.mark.parametrize(
    "field,value", [("race_id", "other"), ("route_id", "other"), ("leg_index", 1)]
)
def test_temporal_wind_does_not_leak_between_races_or_legs(field, value):
    state = update([110, 190], 1000)["state"]
    rows = samples([90])
    rows[0].update(timestamp_ms=2000)
    rows[0][field] = value
    with pytest.raises(ValueError, match="same fleet/leg"):
        update_upwind_wind(
            rows, comparison_group="fleet", upwind_axis_deg=150, previous_state=state
        )


def test_temporal_wind_rejects_mixed_fleets_and_invalid_state_or_axis():
    rows = samples([90])
    state = update([110, 190], 1000)["state"]
    with pytest.raises(ValueError, match="same fleet/leg"):
        update_upwind_wind(
            rows, comparison_group="other", upwind_axis_deg=150, previous_state=state
        )
    for bad in ({}, {"timestamp_ms": 1000, "wind_from_deg": float("nan")}, False):
        with pytest.raises(ValueError, match="Invalid previous"):
            update([90], 2000, bad)
    with pytest.raises(ValueError, match="finite bearing"):
        update([90], 2000, state, axis=float("nan"))


def test_empty_snapshot_does_not_advance_state_and_observations_are_not_mutated():
    assert update([], 1000)["state"] is None
    state = update([110, 190], 1000)["state"]
    with pytest.raises(ValueError, match="nonempty snapshot"):
        update([], 2000, state)
    rows = samples([90])
    before = deepcopy(rows)
    update_upwind_wind(
        rows, comparison_group="fleet", upwind_axis_deg=150, previous_state=state
    )
    assert rows == before


def test_ranking_wrapper_passes_temporal_wind_to_actual_ranks():
    first = rank_upwind_snapshot(samples([320, 60]), comparison_group="fleet")
    rows = samples([300])
    rows[0]["timestamp_ms"] = 11000
    next_result = rank_upwind_snapshot(
        rows, comparison_group="fleet", previous_wind_state=first["wind"]["state"]
    )
    assert next_result["wind"]["wind_from_deg"] == 10
    assert next_result["rows"][0]["rank_wind_source"] == "held_previous"
    assert next_result["rows"][0]["rank_wind_from_deg"] == 10
    assert next_result["rows"][0]["rank_wind_age_s"] == 1
    expected = rank_leg_snapshot(
        rows, comparison_group="fleet", leg_type="upwind", wind_from_deg=10
    )
    assert next_result["rows"][0]["rank_score_m"] == expected[0]["rank_score_m"]
