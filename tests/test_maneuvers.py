import math

import pytest

from sail_data.maneuvers import (
    Track,
    build_maneuver_analysis,
    classify_turn,
    detect_turns,
    execution,
)


def trajectory(headings, speeds=None):
    lat, lon = 0, 0
    rows = [
        dict(
            timestamp_ms=0,
            latitude_clean=lat,
            longitude_clean=lon,
            segment_id=0,
            source_record=2,
        )
    ]
    for i, heading in enumerate(headings):
        speed = speeds[i] if speeds else 2
        lat += speed * math.cos(math.radians(heading)) / 111195.08023
        lon += speed * math.sin(math.radians(heading)) / 111195.08023
        rows.append(
            dict(
                timestamp_ms=(i + 1) * 1000,
                latitude_clean=lat,
                longitude_clean=lon,
                segment_id=0,
                source_record=i + 3,
            )
        )
    return rows


def wind(_):
    return dict(fromDeg=0, source="held_previous", ageS=80)


def test_classification_wraps_north_and_distinguishes_gybes_and_roundings():
    assert classify_turn([45, 20, 359, 320], 0) == "tack"
    assert classify_turn([140, 175, 190, 220], 0) == "gybe"
    assert classify_turn([40, 70, 100], 0) == "course_change"
    assert classify_turn([40, 350, 20, 320], 0) == "unclassified"
    assert classify_turn([45, 320], None) == "unclassified"


def test_stable_turn_is_single_event_after_individual_start():
    track = Track(trajectory([40] * 20 + [20, 0, 340] + [320] * 30), 0)
    events = detect_turns(track, 0, 53, lambda t: 0, wind)
    assert len(events) == 1
    event = events[0]
    assert event["type"] == "tack"
    assert event["wind"]["source"] == "held_previous"
    assert 18 <= event["start"] <= 21
    assert detect_turns(track, 24, 53, lambda t: 0, wind) == []


def test_small_wobble_and_gps_holes_do_not_become_tacks():
    assert (
        detect_turns(
            Track(trajectory([40, 42, 38, 39] * 20), 0), 0, 80, lambda t: 0, wind
        )
        == []
    )
    rows = trajectory([40] * 20 + [320] * 30)
    rows = [r for r in rows if not 18000 <= r["timestamp_ms"] <= 30000]
    assert detect_turns(Track(rows, 0), 0, 50, lambda t: 0, wind) == []


def test_recovery_waits_until_turn_end_and_requires_three_seconds():
    track = Track(trajectory([40] * 40, [2] * 10 + [0.5] * 10 + [2] * 20), 0)
    result = execution(track, dict(start=10, end=20), 40, 0)
    assert result["entryKnots"] == pytest.approx(2 * 3600 / 1852, rel=1e-6)
    assert result["recoveryS"] == 10
    assert result["recoveryEndS"] == 20
    assert result["recoveryStatus"] == "recovered"
    no_recovery = execution(track, dict(start=10, end=15), 19, 0)
    assert no_recovery["recoveryStatus"] == "not_recovered"
    assert no_recovery["recoveryS"] is None
    assert (
        execution(track, dict(start=10, end=20), 40, 5)["recoveryStatus"]
        == "insufficient_data"
    )


def test_weighted_speed_intervals_are_not_display_sample_means():
    track = Track(trajectory([40] * 20, [1] * 5 + [3] * 15), 0)
    assert track.window(0, 20)["mean"] == pytest.approx(2.5 * 3600 / 1852, rel=1e-6)
    assert track.window(-1, 4) is None


def test_full_analysis_keeps_passages_without_gps_and_compares_across_marks():
    route = [
        dict(
            race_id="r",
            route_id="route",
            sequence=i,
            control_id=str(i),
            source_record=i + 2,
        )
        for i in range(3)
    ]
    boats = [dict(competitor_id=k, class_id="c") for k in ("a", "b", "no-gps")]
    passes = [
        dict(
            race_id="r",
            competitor_id=b["competitor_id"],
            sequence=i,
            control_id=str(i),
            timestamp_unix_ms=t * 1000,
            source_record=10 + j * 3 + i,
        )
        for j, b in enumerate(boats)
        for i, t in enumerate((0, 22 + j, 60))
    ]
    rows = []
    for key in ("a", "b"):
        for r in trajectory([40] * 20 + [20, 0, 340] + [320] * 37):
            leg = 0 if r["timestamp_ms"] < 22000 else 1
            rows.append(
                {
                    **r,
                    "competitor_id": key,
                    "leg_index": leg,
                    "geometry_status": "available",
                    "geometry_origin_points": [[leg * 0.0003, 0]],
                    "geometry_destination_points": [[(leg + 1) * 0.0003, 0]],
                }
            )
    race = dict(
        startUtc="1970-01-01T00:00:00Z",
        boats=[dict(id=k, name=k) for k in ("a", "b")],
        backendWind=[
            dict(t=t, fromDeg=0, source="held_previous", ageS=10)
            for t in range(0, 61, 5)
        ],
        source=dict(samplingSeconds=5),
    )
    result = build_maneuver_analysis(
        rows,
        meta=dict(race_id="r", race_start_utc=race["startUtc"]),
        boats=boats,
        route=route,
        passings=passes,
        race=race,
    )
    assert len(result["marks"]) == 3
    assert next(m for m in result["marks"] if m["boatId"] == "no-gps")["speeds"] == []
    event = next(e for e in result["events"] if e["boatId"] == "a")
    assert event["markSequences"] == [1]
    assert next(c for c in event["comparisons"] if c["boatId"] == "b")[
        "gain30M"
    ] == pytest.approx(0)
    assert (
        next(c for c in event["comparisons"] if c["boatId"] == "no-gps")["gain30M"]
        is None
    )
