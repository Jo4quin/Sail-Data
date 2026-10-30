from copy import deepcopy

import pytest

from sail_data.cleaning import flag_fleet_speeds
from sail_data.legs import assign_legs


def inputs(sequences=(0, 1, 2, 3), times=(0, 1000, 2000, 3000)):
    route = [
        dict(
            race_id="r",
            route_id="course",
            sequence=str(i),
            control_id=control,
            source_record=i + 2,
        )
        for i, control in enumerate(["start", "mark", "mark", "finish"])
    ]
    visits = [
        dict(
            race_id="r",
            competitor_id="b",
            sequence=str(i),
            control_id=route[i]["control_id"],
            timestamp_unix_ms=str(t),
            source_record=j + 10,
        )
        for j, (i, t) in enumerate(zip(sequences, times, strict=True))
    ]
    rows = [
        dict(race_id="r", competitor_id="b", timestamp_ms=t, source_record=i + 100)
        for i, t in enumerate([-1, 0, 500, 1000, 2000, 2999, 3000, 4000])
    ]
    return rows, route, visits


def test_boundaries_repeated_marks_and_source_traceability():
    rows, route, visits = inputs()
    original = deepcopy((rows, route, visits))
    result = assign_legs(rows, route[::-1], visits[::-1])
    assert (rows, route, visits) == original
    assert [r["leg_index"] for r in result] == [None, 0, 0, 1, 2, 2, None, None]
    assert result[0]["leg_status"] == "before_first_passing"
    assert result[-1]["leg_status"] == "after_last_control"
    assert result[2]["leg_elapsed_s"] == 0.5
    assert result[2]["leg_passing_source_records"] == [10, 11]
    assert result[4]["leg_route_source_records"] == [4, 5]
    assert result[3]["next_control_id"] == "mark"
    assert result[4]["next_control_id"] == "finish"
    assert all(r["leg_assignment_mode"] == "retrospective" for r in result)


def test_incomplete_prefix_does_not_extend_last_leg_forever():
    rows, route, visits = inputs((0, 1), (0, 1000))
    result = assign_legs(rows, route, visits)
    assert result[2]["leg_index"] == 0
    assert result[3]["leg_status"] == "missing_next_passing"
    assert result[-1]["leg_index"] is None


def test_missing_middle_passing_does_not_skip_a_leg():
    rows, route, visits = inputs((0, 2, 3), (0, 2000, 3000))
    result = assign_legs(rows, route, visits)
    assert result[2]["leg_status"] == "missing_next_passing"
    assert result[4]["leg_index"] == 2


def test_missing_start_does_not_use_race_or_tracking_start_as_a_passing():
    rows, route, visits = inputs((1, 2), (1000, 2000))
    result = assign_legs(rows, route, visits)
    assert result[2]["leg_status"] == "before_first_passing"
    assert result[3]["leg_index"] == 1


@pytest.mark.parametrize("times", [(0, 1000, 2000, 1500), (0, 1000, 1000, 3000)])
def test_inconsistent_times_disable_assignment_without_deleting_positions(times):
    rows, route, visits = inputs(times=times)
    result = assign_legs(rows, route, visits)
    assert len(result) == len(rows)
    assert all(r["leg_status"] == "invalid_passings" for r in result)
    assert result[0]["leg_errors"] == ["nonincreasing_passing_times"]


@pytest.mark.parametrize(
    "change,error",
    [
        ({"control_id": "wrong"}, "passing_route_mismatch"),
        ({"sequence": "99"}, "passing_route_mismatch"),
        ({"timestamp_unix_ms": "1.5"}, "invalid_passing_number"),
    ],
)
def test_bad_passings_keep_reason(change, error):
    rows, route, visits = inputs()
    visits[1].update(change)
    result = assign_legs(rows, route, visits)
    assert result[2]["leg_status"] == "invalid_passings"
    assert error in result[2]["leg_errors"]


def test_no_passings_and_duplicate_passings():
    rows, route, visits = inputs()
    assert all(
        r["leg_status"] == "missing_passings" for r in assign_legs(rows, route, [])
    )
    result = assign_legs(rows, route, visits + [visits[1]])
    assert "duplicate_passing_sequence" in result[0]["leg_errors"]


def test_wrong_boat_or_race_and_ambiguous_route_fail():
    rows, route, visits = inputs()
    with pytest.raises(ValueError, match="another race/boat"):
        assign_legs(rows, route, [{**visits[0], "competitor_id": "other"}])
    with pytest.raises(ValueError, match="one race/boat"):
        assign_legs(rows + [{**rows[0], "race_id": "other"}], route, visits)
    with pytest.raises(ValueError, match="unique and contiguous"):
        assign_legs(rows, route + [route[0]], visits)


def test_assigned_legs_feed_detector_without_mixing_legs():
    base, route, visits = inputs()
    rows = []
    for boat, start, speed in [("a", 0, 2), ("b", 0, 2), ("c", 0, 4), ("d", -1000, 20)]:
        telemetry = [
            {
                **base[2],
                "competitor_id": boat,
                "speed_kmh_parsed": speed,
                "speed_input_issue": None,
            }
        ]
        own_visits = [
            {
                **v,
                "competitor_id": boat,
                "timestamp_unix_ms": str(int(v["timestamp_unix_ms"]) + start),
            }
            for v in visits
        ]
        rows.extend(assign_legs(telemetry, route, own_visits))
    result = flag_fleet_speeds(rows)
    assert [r["leg_index"] for r in result] == [0, 0, 0, 1]
    assert [r["speed_suspect"] for r in result] == [False, False, True, False]
    assert result[-1]["speed_detector_status"] == "insufficient_boats"
