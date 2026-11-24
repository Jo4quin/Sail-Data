"""Causality, sample eligibility, target alignment and event separation of the pilot."""

from copy import deepcopy

import pytest

from experiments.predictor.features import (
    boat_motion,
    feature_frames,
    first_axis,
    index_raw,
)
from experiments.predictor.run import split_events, targets_from_session


def gps():
    return [
        dict(
            competitor_id=b,
            timestamp_unix_ms=t,
            latitude=t / 1000 * 0.00001,
            longitude=sign * t / 1000 * 0.00001,
            source_record=i + 2,
        )
        for i, (b, sign, t) in enumerate(
            (b, sign, t)
            for b, sign in (("a", -1), ("b", 1))
            for t in range(0, 120001, 5000)
        )
    ]


def frames(raw, passes):
    return list(
        feature_frames(
            raw,
            passes,
            boats={"a", "b"},
            race_id="r",
            route_id="route",
            axis=dict(origin=(0, 0), length_m=1000, bearing_deg=0, available_at_ms=0),
            start_ms=0,
            end_ms=90000,
            anchor_ms=0,
        )
    )


def test_future_positions_and_passings_cannot_change_features_or_wind():
    raw = gps()
    passes = [
        dict(competitor_id=b, timestamp_unix_ms=t, sequence=seq)
        for b in ("a", "b")
        for t, seq in ((0, 0), (100000, 1))
    ]
    original = [r for r in frames(raw, passes) if r["decision_ms"] <= 30000]
    assert len(original) == 2
    changed = deepcopy(raw)
    for r in changed:
        if r["timestamp_unix_ms"] > 30000:
            r.update(latitude=10, longitude=30)
    past_passes = [r for r in passes if r["timestamp_unix_ms"] <= 30000]
    assert [
        r for r in frames(changed, past_passes) if r["decision_ms"] <= 30000
    ] == original
    assert all(r["feature_available_at_ms"] <= r["decision_ms"] for r in original)
    assert {r["wind_source"] for r in original} == {"estimated_tack_bisector"}


def test_no_future_interpolation_or_stale_or_conflicting_positions():
    raw = [r for r in gps() if r["competitor_id"] == "a"]
    track = index_raw(raw, {"a"})["a"]
    motion = boat_motion(track, 32000)
    assert motion["available_at_ms"] == 30000
    assert motion["gps_age_s"] == 2
    assert boat_motion(index_raw(raw[:7], {"a"})["a"], 42000) is None
    assert (
        boat_motion(
            index_raw(
                [r for r in raw if r["timestamp_unix_ms"] not in (15000, 20000)], {"a"}
            )["a"],
            30000,
        )
        is None
    )
    conflict = {**raw[6], "longitude": 40, "source_record": 1000}
    assert boat_motion(index_raw([*raw, conflict], {"a"})["a"], 30000) is None


def test_axis_uses_only_reported_controls_at_start():
    route = [
        dict(
            race_id="r",
            sequence=i,
            control_id=k,
            positioned_item_ids=k,
            source_record=i + 2,
        )
        for i, k in enumerate(("start", "mark"))
    ]
    controls = [
        dict(
            race_id="r",
            positioned_item_id=k,
            latitude=lat,
            longitude=0,
            timestamp_unix_ms=t,
            source_record=i + 2,
        )
        for i, (k, lat, t) in enumerate(
            (("start", 0, 0), ("mark", 0.01, 0), ("mark", 0.5, 20000))
        )
    ]
    assert first_axis(controls, route, "r", 0) == first_axis(
        controls[:2], route, "r", 0
    )
    with pytest.raises(ValueError, match="unavailable"):
        first_axis(controls[1:], route, "r", 0)


def test_labels_are_shifted_from_display_end_to_decision_start():
    start = dict(leg=0, legType="upwind", timestampMs=1000)
    point = dict(
        leg=0,
        gainStatus="computed",
        gainStartMs=1000,
        gainEndMs=31000,
        timestampMs=31000,
        gainM=-7,
        gainPeers=8,
    )
    labels = targets_from_session(dict(boats=[dict(id="a", points=[start, point])]))
    assert labels[("a", 1000)]["target_gain_m"] == -7
    assert ("a", 31000) not in labels
    with pytest.raises(ValueError, match="horizon"):
        targets_from_session(
            dict(boats=[dict(id="a", points=[start, {**point, "gainEndMs": 32000}])])
        )


def test_label_uses_upwind_type_at_start_even_when_end_type_changes():
    start = dict(leg=0, legType="upwind", timestampMs=1000)
    end = dict(
        leg=0,
        legType="reach",
        gainStatus="computed",
        gainStartMs=1000,
        gainEndMs=31000,
        timestampMs=31000,
        gainM=4,
        gainPeers=8,
    )
    labels = targets_from_session(
        dict(
            boats=[
                dict(id="upwind_at_start", points=[start, end]),
                dict(
                    id="reach_at_start",
                    points=[
                        {**start, "legType": "reach"},
                        {**end, "legType": "upwind"},
                    ],
                ),
                dict(id="missing_start", points=[{**end, "legType": "upwind"}]),
            ]
        )
    )
    assert set(labels) == {("upwind_at_start", 1000)}


def test_chronological_split_never_shares_an_event_or_race():
    entries = [
        dict(id=f"r{e}-{r}", eventId=f"e{e}", date=f"2026-{e + 1:02}-01")
        for e in range(10)
        for r in range(2)
    ]
    assignment, events = split_events(entries)
    assert [len(events[p]) for p in ("train", "validation", "test")] == [6, 2, 2]
    for e in range(10):
        assert assignment[f"r{e}-0"] == assignment[f"r{e}-1"]
    assert set(events["train"]).isdisjoint(events["test"])
