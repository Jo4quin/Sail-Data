from copy import deepcopy

import pytest

from sail_data.fleet_ranking import rank_fleet_snapshot
from sail_data.pipeline import process_fleet_rankings
from sail_data.ranking import rank_leg_snapshot


def leg(index, headings, destination=(0.01, 0), timestamp=1000):
    return [
        dict(
            race_id="race",
            route_id="route",
            competitor_id=f"{index}-{i}",
            timestamp_ms=timestamp,
            source_record=f"{timestamp}-{index}-{i}",
            leg_index=index,
            leg_status="assigned",
            geometry_status="available",
            geometry_origin_points=[[0, 0]],
            geometry_destination_points=[list(destination)],
            latitude_clean=0.001 * (i + 1),
            longitude_clean=0.001,
            gps_course_deg=h,
            gps_speed_mps=2,
            interval_usable=True,
            gps_uses_reconstructed_positions=False,
        )
        for i, h in enumerate(headings)
    ]


def run(rows, previous=None, **kwargs):
    return rank_fleet_snapshot(
        rows,
        comparison_group="fleet",
        reference_upwind_leg=0,
        previous_state=previous,
        **kwargs,
    )


def test_three_leg_types_choose_their_rank_methods_using_only_upwind_boats():
    rows = (
        leg(0, [320, 40])
        + leg(1, [150, 210], (0, 0.01))
        + leg(2, [60, 300], (-0.01, 0))
    )
    original = deepcopy(rows)
    result = run(rows)
    assert rows == original
    assert result["wind"]["wind_from_deg"] == 0
    assert result["wind"]["reference_leg_index"] == 0
    assert result["wind"]["used_boats"] == 2
    assert [r["leg_type"] for r in result["legs"]] == ["upwind", "reach", "downwind"]
    for index, kind in enumerate(("upwind", "reach", "downwind")):
        expected = rank_leg_snapshot(
            [r for r in rows if r["leg_index"] == index],
            comparison_group="fleet",
            leg_type=kind,
            wind_from_deg=0 if kind == "upwind" else None,
        )
        actual = [r for r in result["rows"] if r["leg_index"] == index]
        assert [
            (r["leg_rank"], r["rank_score_m"], r["rank_method"]) for r in actual
        ] == [(r["leg_rank"], r["rank_score_m"], r["rank_method"]) for r in expected]
        assert all(r["rank_compared_boats"] == 2 for r in actual)
    permuted = run(rows[::-1])
    assert permuted["wind"] == result["wind"]
    assert permuted["rows"] == result["rows"][::-1]


def test_single_tack_holds_fleet_wind_and_does_not_change_other_leg_classification():
    first = run(leg(0, [320]))
    assert first["wind"]["source"] == "course_axis"
    second = run(leg(0, [320, 40], timestamp=2000), first["state"])
    before = deepcopy(second)
    # A changed course on one tack alone must not rotate the shared wind.
    third = run(
        leg(0, [300], timestamp=3000) + leg(1, [90], (0, 0.01), 3000), second["state"]
    )
    assert second == before
    assert third["wind"]["wind_from_deg"] == 0
    assert third["wind"]["source"] == "held_previous"
    assert third["wind"]["wind_age_s"] == 1
    assert third["legs"][1]["leg_wind_angle_deg"] == pytest.approx(90)
    assert third["rows"][1]["leg_type_wind_reference_leg"] == 0


def test_average_classifies_legs_while_instantaneous_wind_still_sets_upwind_ranks():
    first = run(leg(0, [320, 40]))
    rows = leg(0, [290, 10], timestamp=2000) + leg(1, [90], (0, 0.01), 2000)
    result = run(rows, first["state"])
    assert result["wind"]["ins_wind_from_deg"] == 330
    assert result["wind"]["avg_wind_from_deg"] == 345
    reach = result["rows"][-1]
    assert reach["leg_type"] == "reach"  # INS=330 would give 120 degrees: downwind.
    assert reach["leg_type_wind_from_deg"] == 345
    assert reach["leg_type_wind_source"] == "circular_mean_bisectors"
    assert reach["leg_wind_angle_deg"] == pytest.approx(105)
    assert result["rows"][0]["rank_wind_from_deg"] == 330
    later = run(leg(1, [90], (0, 0.01), 9000), result["state"])
    assert later["wind"]["avg_wind_from_deg"] == 345
    assert later["rows"][0]["leg_type_wind_age_s"] == 7


def test_new_upwind_leg_starts_own_average_and_keeps_old_one_until_first_bisector():
    first = run(leg(0, [320, 40]))
    second = run(leg(3, [320], timestamp=2000), first["state"])
    assert second["wind"]["average"]["samples"] == 0
    assert second["wind"]["avg_wind_from_deg"] == 0
    assert second["rows"][0]["leg_type_wind_reference_leg"] == 0
    third = run(leg(3, [320, 60], timestamp=3000), second["state"])
    assert third["wind"]["avg_wind_from_deg"] == pytest.approx(10)
    assert third["wind"]["average"]["samples"] == 1
    assert third["rows"][0]["leg_type_wind_reference_leg"] == 3
    assert third["state"]["upwind_states"]["0"]["average"]["samples"] == 1


def test_instantaneous_excursion_does_not_admit_reach_when_average_still_says_reach():
    first = run(leg(0, [320, 40]))
    second = run(leg(0, [290, 10], timestamp=2000), first["state"])
    # Westbound reach is 75 degrees from AVG=345, but 60 from INS=330.
    third = run(leg(1, [270], (0, -0.01), 3000), second["state"])
    assert third["wind"]["candidate_legs"] == []
    assert third["wind"]["avg_wind_from_deg"] == 345
    assert third["rows"][0]["leg_type"] == "reach"
    assert "1" not in third["state"]["upwind_states"]


def test_missing_seed_or_initial_axis_does_not_invent_an_average():
    missing = run(leg(1, [90], (0, 0.01)))
    assert missing["wind"]["avg_wind_from_deg"] is None
    assert missing["wind"]["avg_wind_status"] == "unavailable"
    first = run(leg(0, [320]))
    assert first["wind"]["avg_wind_from_deg"] is None
    assert first["rows"][0]["leg_type_wind_source"] == "course_axis"


def test_ambiguous_average_keeps_last_usable_reference_and_reports_its_age():
    result = None
    # Wide configured ceñida sector keeps the seed eligible during the test turn.
    for i, direction in enumerate(range(0, 360, 30), 1):
        result = run(
            leg(
                0, [(direction - 40) % 360, (direction + 40) % 360], timestamp=i * 1000
            ),
            result["state"] if result else None,
            upwind_max_deg=179,
            downwind_min_deg=179.5,
        )
        if i == 11:
            previous_average = result["wind"]["avg_wind_from_deg"]
    assert result["wind"]["average"]["status"] == "ambiguous_direction"
    assert result["wind"]["avg_wind_from_deg"] == previous_average
    assert result["wind"]["avg_wind_status"] == "held_ambiguous_average"
    assert result["rows"][0]["leg_type_wind_age_s"] == 1


def test_fleet_requires_replay_of_state_that_does_not_contain_average_history():
    first = run(leg(0, [320, 40]))
    del first["state"]["average_reference"]
    with pytest.raises(ValueError, match="Replay fleet"):
        run(leg(0, [320], timestamp=2000), first["state"])


def test_wind_carries_between_legs_without_future_data_and_reports_age():
    first = run(leg(0, [320, 40]))
    second = run(leg(1, [90], (0, 0.01), 5000), first["state"])
    assert second["wind"]["source"] == "held_previous"
    assert second["wind"]["used_boats"] == 0
    assert second["wind"]["wind_age_s"] == 4
    assert second["rows"][0]["leg_type"] == "reach"
    assert second["rows"][0]["leg_type_wind_timestamp_ms"] == 1000
    third = run(leg(2, [180], (-0.01, 0), 8000), second["state"])
    assert third["wind"]["wind_age_s"] == 7
    assert third["rows"][0]["leg_type"] == "downwind"


def test_new_upwind_leg_is_found_with_previous_wind_and_starts_its_own_state():
    first = run(leg(0, [320, 40]))
    second = run(leg(3, [320], timestamp=2000), first["state"])
    assert second["wind"]["reference_leg_index"] == 3
    assert second["wind"]["source"] == "course_axis"
    assert second["state"]["upwind_states"]["3"]["calibration"] is None
    third = run(leg(3, [320, 60], timestamp=3000), second["state"])
    assert third["wind"]["wind_from_deg"] == 10
    assert third["wind"]["source"] == "estimated_tack_bisector"
    assert third["wind"]["reference_leg_index"] == 3


def test_concurrent_upwind_legs_choose_fresh_bisector_over_held_single_tack():
    first = run(leg(0, [320, 40]))
    second = run(
        leg(0, [300], timestamp=2000) + leg(3, [320, 60], timestamp=2000),
        first["state"],
    )
    assert second["wind"]["candidate_legs"] == [3]
    assert second["wind"]["reference_leg_index"] == 3
    assert second["wind"]["wind_from_deg"] == 10
    assert set(second["state"]["upwind_states"]) == {"0", "3"}


def test_missing_seed_never_self_confirms_another_leg_as_upwind():
    result = run(leg(1, [90, 100], (0, 0.01)))
    assert result["wind"]["status"] == "missing_upwind_reference"
    assert result["state"]["upwind_states"] == {}
    assert all(r["leg_type"] is None and r["leg_rank"] is None for r in result["rows"])
    assert all(r["rank_status"] == "unclassified_leg" for r in result["rows"])
    following = run(leg(0, [320, 40], timestamp=2000), result["state"])
    assert following["wind"]["source"] == "estimated_tack_bisector"


def test_unassigned_and_invalid_geometry_rows_are_preserved_without_rank():
    rows = leg(0, [320, 40]) + leg(1, [90], (0, 0.01)) + leg(2, [180], (-0.01, 0))
    rows[2].update(leg_status="missing_passings", leg_index=None)
    rows[3]["geometry_status"] = "unavailable_control_geometry"
    result = run(rows)
    assert len(result["rows"]) == 4
    assert result["rows"][2]["rank_status"] == "unassigned_leg"
    assert result["rows"][3]["rank_status"] == "unavailable_geometry"
    assert result["rows"][2]["leg_rank"] is result["rows"][3]["leg_rank"] is None


@pytest.mark.parametrize(
    "field,value", [("race_id", "other"), ("route_id", "other"), ("timestamp_ms", 999)]
)
def test_mixed_snapshot_context_is_rejected(field, value):
    rows = leg(0, [320, 40]) + leg(1, [90], (0, 0.01))
    rows[-1][field] = value
    with pytest.raises(ValueError, match="one race, route and exact timestamp"):
        run(rows)


def test_duplicate_competitor_on_different_legs_is_rejected():
    rows = leg(0, [320, 40]) + leg(1, [90], (0, 0.01))
    rows[-1]["competitor_id"] = rows[0]["competitor_id"]
    with pytest.raises(ValueError, match="across all legs"):
        run(rows)


@pytest.mark.parametrize("timestamp", [1000, 500])
def test_nonincreasing_time_is_rejected(timestamp):
    first = run(leg(0, [320, 40]))
    with pytest.raises(ValueError, match="earlier state"):
        run(leg(0, [320], timestamp=timestamp), first["state"])


def test_state_cannot_cross_fleets_races_routes_or_reference_seeds():
    first = run(leg(0, [320, 40]))
    for changes in ({"comparison_group": "other"}, {"reference_upwind_leg": 3}):
        options = dict(comparison_group="fleet", reference_upwind_leg=0)
        options.update(changes)
        with pytest.raises(ValueError, match="earlier state"):
            rank_fleet_snapshot(
                leg(0, [320], timestamp=2000), previous_state=first["state"], **options
            )
    for field in ("race_id", "route_id"):
        rows = leg(0, [320], timestamp=2000)
        rows[0][field] = "other"
        with pytest.raises(ValueError, match="earlier state"):
            run(rows, first["state"])


def test_invalid_thresholds_empty_input_and_invalid_leg_fail():
    with pytest.raises(ValueError, match="nonempty"):
        run([])
    with pytest.raises(ValueError, match="upwind_max_deg"):
        run(leg(0, [320]), upwind_max_deg=120, downwind_min_deg=60)
    rows = leg(0, [320])
    rows[0]["leg_index"] = True
    with pytest.raises(ValueError, match="leg_index"):
        run(rows)


def test_pipeline_stage_connects_times_preserves_order_and_keeps_per_leg_ranks():
    rows = leg(0, [320, 40]) + leg(1, [90], (0, 0.01), 5000)
    rows = rows[::-1]
    before = deepcopy(rows)
    output, reports = process_fleet_rankings(
        rows, comparison_group="fleet", reference_upwind_leg=0
    )
    assert rows == before
    assert [r["source_record"] for r in output] == [r["source_record"] for r in rows]
    assert [r["timestamp_ms"] for r in reports] == [1000, 5000]
    assert output[0]["leg_type"] == "reach"
    assert output[0]["rank_method"] == "course_projection"
    assert output[0]["leg_type_wind_age_s"] == 4
    assert [r["leg_type"] for r in output[1:]] == ["upwind", "upwind"]


def test_pipeline_stage_rejects_multiple_races_and_duplicates_and_accepts_empty():
    options = dict(comparison_group="fleet", reference_upwind_leg=0)
    assert process_fleet_rankings([], **options) == ([], [])
    rows = leg(0, [320])
    with pytest.raises(ValueError, match="one observation"):
        process_fleet_rankings(rows * 2, **options)
    later = leg(0, [320], timestamp=2000)
    later[0]["race_id"] = "other"
    with pytest.raises(ValueError, match="earlier state"):
        process_fleet_rankings(rows + later, **options)
