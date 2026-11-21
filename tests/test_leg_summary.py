from copy import deepcopy

import pytest

from sail_data.gps import distance_and_bearing
from sail_data.leg_summary import build_leg_summary


def summary(tracks=(), timings=None, boats=None):
    timings = (
        timings if timings is not None else {"a": [(0, 2000), (1, 12000), (2, 22000)]}
    )
    boats = boats or [dict(competitor_id=k, class_id="optimist") for k in timings]
    route = [
        dict(
            race_id="r",
            route_id="route",
            sequence=str(i),
            control_id=str(i),
            source_record=i + 2,
        )
        for i in range(3)
    ]
    passes = [
        dict(
            race_id="r",
            competitor_id=k,
            sequence=str(i),
            control_id=str(i),
            timestamp_unix_ms=str(t),
            source_record=n + 2,
        )
        for n, (k, i, t) in enumerate(
            (k, i, t) for k, times in timings.items() for i, t in times
        )
    ]
    return build_leg_summary(
        tracks,
        meta=dict(race_id="r", race_start_utc="1970-01-01T00:00:00Z"),
        boats=boats,
        route=route,
        passings=passes,
    )


def point(t, lon, segment=0):
    return dict(
        competitor_id="a",
        timestamp_ms=t,
        latitude_clean=0,
        longitude_clean=lon,
        segment_id=segment,
    )


def test_gun_start_clipped_distance_time_weighted_speed_and_input_unchanged():
    tracks = [
        point(-2000, -0.00002),
        point(8000, 0.00008),
        point(18000, 0.00018),
        point(22000, 0.00022),
    ]
    original = deepcopy(tracks)
    legs = summary(tracks)["boats"][0]["legs"]
    assert legs[0]["durationS"] == 12  # includes two seconds before crossing
    assert legs[1]["durationS"] == 10
    assert legs[0]["observedS"] == 12
    assert legs[0]["coverage"] == 1
    expected = distance_and_bearing((0, 0), (0, 0.00012))[0]
    assert legs[0]["distanceM"] == pytest.approx(expected)
    assert legs[0]["meanSpeedKnots"] == pytest.approx(expected / 12 * 3600 / 1852)
    assert tracks == original


def test_holes_and_segment_boundaries_are_not_bridged():
    tracks = [
        point(0, 0),
        point(2000, 0.00002),
        point(4000, 0.00004, 1),
        point(20000, 0.0002, 1),
    ]
    leg = summary(tracks)["boats"][0]["legs"][0]
    assert leg["observedS"] == 2
    assert leg["coverage"] == pytest.approx(2 / 12)
    assert leg["status"] == "partial_gps"
    assert leg["distanceM"] > 0


def test_ranks_include_no_gps_ties_and_separate_classes():
    timings = {
        "a": [(0, 0), (1, 12000)],
        "b": [(0, 0), (1, 10000)],
        "c": [(0, 0), (1, 10000)],
        "d": [(0, 0), (1, 9000)],
    }
    boats = [
        dict(competitor_id=k, class_id="other" if k == "d" else "optimist")
        for k in timings
    ]
    result = summary(timings=timings, boats=boats)["boats"]
    a, b, c, d = [x["legs"][0] for x in result]
    assert (a["passageRank"], b["passageRank"], c["passageRank"], d["passageRank"]) == (
        3,
        1,
        1,
        1,
    )
    assert a["rankedBoats"] == 3
    assert a["leaderGapS"] == a["leaderGapChangeS"] == 2
    assert a["distanceM"] is None
    assert a["coverage"] == 0


def test_missing_origin_keeps_recorded_end_rank_but_no_duration():
    legs = summary(timings={"a": [(0, 0), (2, 20000)]})["boats"][0]["legs"]
    assert legs[0]["endMs"] is None
    assert legs[1]["passageRank"] == 1
    assert legs[1]["durationS"] is None
    assert legs[1]["leaderGapChangeS"] is None


def test_duplicate_passage_disables_metrics_and_rank():
    leg = summary(timings={"a": [(0, 0), (1, 10000), (1, 12000)]})["boats"][0]["legs"][
        0
    ]
    assert leg["status"] == "invalid_passages"
    assert leg["durationS"] is None
    assert leg["passageRank"] is None


def test_stationary_gps_is_zero_not_missing():
    leg = summary([point(0, 0), point(10000, 0), point(12000, 0)])["boats"][0]["legs"][
        0
    ]
    assert leg["distanceM"] == leg["meanSpeedKnots"] == 0
    assert leg["coverage"] == 1
