import math
from copy import deepcopy

import pytest

from sail_data.relative_gain import (
    neighbor_count_for_fleet,
    relative_gain_between_snapshots,
)


def point(north, east=0):
    return [math.degrees(north / 6371008.8), math.degrees(east / 6371008.8)]


def snapshot(positions, timestamp=1000, gate=False):
    return [
        dict(
            race_id="race",
            route_id="route",
            leg_index=0,
            leg_status="assigned",
            timestamp_ms=timestamp,
            competitor_id=boat,
            source_record=f"{boat}-{timestamp}",
            latitude_clean=point(north, east)[0],
            longitude_clean=point(north, east)[1],
            geometry_status="available",
            geometry_origin_points=[point(-200 if gate else 0)],
            geometry_destination_points=[point(0, -10), point(0, 10)]
            if gate
            else [point(1000)],
        )
        for boat, north, east in positions
    ]


def gain(start, end, **kwargs):
    # Small geometric fixtures deliberately use a configurable small minimum.
    n = kwargs.pop("neighbor_count", 1)
    fleet_size = max(n + 1, len({r["competitor_id"] for r in start + end}))
    return relative_gain_between_snapshots(
        start,
        end,
        comparison_group="fleet",
        leg_type=kwargs.pop("leg_type", "reach"),
        fleet_size=fleet_size,
        neighbor_fraction=0.01,
        min_neighbors=n,
        **kwargs,
    )


def test_median_gain_can_be_positive_without_passing_anyone_and_has_evidence():
    start = snapshot([("B", 100, 0), ("A", 120, 0), ("C", 110, 0), ("D", 95, 0)])
    end = snapshot([("B", 130, 0), ("A", 138, 0), ("C", 134, 0), ("D", 121, 0)], 31000)
    original = deepcopy((start, end))
    row = gain(start, end, neighbor_count=3)[0]
    assert row["relative_gain_status"] == "computed"
    assert row["relative_gain_m"] == pytest.approx(6)
    assert row["positions_gained_in_cohort"] == 0
    assert sorted(
        p["gain_m"] for p in row["relative_gain_comparisons"]
    ) == pytest.approx([4, 6, 12])
    assert row["relative_gain_horizon_ms"] == 30000
    assert row["relative_gain_end_source_record"] == "B-31000"
    assert row["relative_gain_comparisons"][0]["start_source_record"] == "D-1000"
    assert (start, end) == original


def test_cohort_is_selected_only_at_start_and_never_replaced_by_new_neighbor():
    start = snapshot([("B", 100, 0), ("A", 110, 0), ("C", 200, 0)])
    end = snapshot([("B", 130, 0), ("A", 115, 0), ("C", 131, 0), ("new", 130, 0)], 2000)
    row = gain(start, end)[0]
    assert row["relative_gain_neighbor_ids"] == ["A"]
    assert row["relative_gain_m"] == pytest.approx(25)
    assert row["positions_gained_in_cohort"] == 1
    permuted = gain(start[::-1], end[::-1])
    assert next(r for r in permuted if r["competitor_id"] == "B") == row


def test_loss_is_negative_and_common_progress_is_zero():
    start = snapshot([("B", 100, 0), ("A", 110, 0)])
    end = snapshot([("B", 105, 0), ("A", 130, 0)], 2000)
    result = gain(start, end)
    assert result[0]["relative_gain_m"] == pytest.approx(-15)
    assert result[1]["relative_gain_m"] == pytest.approx(15)
    end = snapshot([("B", 120, 0), ("A", 130, 0)], 2000)
    assert gain(start, end)[0]["relative_gain_m"] == pytest.approx(0, abs=1e-8)


def test_ties_at_neighbor_cutoff_are_all_included_and_rank_ties_remain_ties():
    start = snapshot([("B", 100, 0), ("A", 110, 0), ("C", 110, 0)])
    end = snapshot([("B", 120, 0), ("A", 120, 0), ("C", 120, 0)], 2000)
    row = gain(start, end)[0]
    assert row["relative_gain_neighbor_ids"] == ["A", "C"]
    assert row["relative_gain_requested_neighbors"] == 1
    assert row["relative_gain_m"] == pytest.approx(10)
    assert row["positions_gained_in_cohort"] == 2


@pytest.mark.parametrize("mode", ["upwind", "reach"])
def test_lateral_motion_does_not_count_as_lost_progress(mode):
    start = snapshot([("B", 100, 0), ("A", 120, 0)])
    end = snapshot([("B", 100, 100), ("A", 120, 0)], 2000)
    kwargs = {"wind_from_deg": 0} if mode == "upwind" else {}
    row = gain(start, end, leg_type=mode, **kwargs)[0]
    assert row["relative_gain_m"] == pytest.approx(0, abs=1e-6)


def test_upwind_uses_initial_wind_in_both_instants_even_if_end_has_new_estimate():
    start = snapshot([("B", 100, 100), ("A", 120, 0)])
    end = snapshot([("B", 100, 100), ("A", 120, 0)], 2000)
    for row in end:
        row["rank_wind_from_deg"] = 90
    row = gain(start, end, leg_type="upwind", wind_from_deg=0)[0]
    assert row["relative_gain_m"] == pytest.approx(0)
    assert row["relative_gain_reference"]["wind_from_deg"] == 0


def test_control_changes_cannot_generate_gain_for_stationary_boats():
    start = snapshot([("B", 100, 100), ("A", 120, 0)])
    end = snapshot([("B", 100, 100), ("A", 120, 0)], 2000)
    for row in end:
        row["geometry_destination_points"] = [point(0, 1000)]
    original = deepcopy(end)
    for mode in ("reach", "downwind"):
        row = gain(start, end, leg_type=mode)[0]
        assert row["relative_gain_m"] == pytest.approx(0)
        assert row["relative_gain_reference"]["controls"][
            "geometry_destination_points"
        ] == [point(1000)]
    assert end == original


@pytest.mark.parametrize(
    "initial,final,expected",
    [
        ((-80, 0), (-60, 0), 10),  # Straight portion, rival advances 10 m.
        ((-80, 0), (-80, 5), -10),  # Lateral motion inside the gate opening.
        ((-60, 90), (-48, 74), 10),  # Circular portion: radius 100 -> 80 m.
        ((-80, 10), (-80, 10.001), -10),  # Continuous straight-to-arc junction.
    ],
)
def test_downwind_gate_gain_uses_straight_and_circular_references(
    initial, final, expected
):
    start = snapshot([("B", *initial), ("A", -100, 0)], gate=True)
    end = snapshot([("B", *final), ("A", -90, 0)], 2000, gate=True)
    row = gain(start, end, leg_type="downwind")[0]
    assert row["relative_gain_m"] == pytest.approx(expected, abs=0.001)


def test_downwind_single_mark_uses_radial_distance():
    start = snapshot([("B", 900, 0), ("A", 880, 0)])
    end = snapshot([("B", 940, 80), ("A", 890, 0)], 2000)
    row = gain(start, end, leg_type="downwind")[0]
    # B remains on the 100 m circle; A closes 10 m, so B loses 10 m.
    assert row["relative_gain_m"] == pytest.approx(-10, abs=0.001)


@pytest.mark.parametrize("missing", ["B", "A"])
def test_missing_target_or_selected_rival_makes_label_unavailable(missing):
    start = snapshot([("B", 100, 0), ("A", 110, 0), ("C", 200, 0)])
    end = [
        r
        for r in snapshot([("B", 120, 0), ("A", 130, 0), ("C", 121, 0)], 2000)
        if r["competitor_id"] != missing
    ]
    row = gain(start, end)[0]
    assert row["relative_gain_status"] == "incomplete_end_cohort"
    assert row["relative_gain_m"] is row["positions_gained_in_cohort"] is None
    assert row["relative_gain_neighbor_ids"] == ["A"]
    assert row["relative_gain_unavailable"] == [
        dict(competitor_id=missing, reason="missing_observation", at="end")
    ]


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"latitude_clean": None}, "invalid_boat_position"),
        ({"geometry_status": "missing"}, "unavailable_geometry"),
    ],
)
def test_invalid_end_data_is_not_repaired_by_initial_geometry(change, reason):
    start = snapshot([("B", 100, 0), ("A", 110, 0)])
    end = snapshot([("B", 120, 0), ("A", 130, 0)], 2000)
    end[1].update(change)
    row = gain(start, end)[0]
    assert row["relative_gain_status"] == "incomplete_end_cohort"
    assert row["relative_gain_unavailable"][0]["reason"] == reason


def test_initial_missing_data_or_wind_and_insufficient_neighbors_are_explicit():
    start = snapshot([("B", 100, 0), ("A", 110, 0)])
    end = snapshot([("B", 120, 0), ("A", 130, 0)], 2000)
    row = gain(start, end, leg_type="upwind")[0]
    assert row["relative_gain_unavailable"][0]["reason"] == "missing_wind"
    assert row["relative_gain_reference"] is None
    assert (
        gain(start, end, neighbor_count=2)[0]["relative_gain_status"]
        == "insufficient_start_neighbors"
    )
    start[1]["latitude_clean"] = float("nan")
    result = gain(start, end)
    assert result[0]["relative_gain_status"] == "insufficient_start_neighbors"
    assert result[1]["relative_gain_status"] == "unavailable_start"


@pytest.mark.parametrize("n", [0, -1, 1.5, True])
def test_invalid_neighbor_count_fails(n):
    with pytest.raises(ValueError, match="min_neighbors"):
        neighbor_count_for_fleet(20, min_neighbors=n)


@pytest.mark.parametrize(
    "size,expected",
    [(1, 0), (6, 5), (20, 8), (41, 8), (42, 9), (50, 10), (100, 20), (200, 40)],
)
def test_proportional_neighbors_with_minimum_and_only_natural_limit(size, expected):
    assert neighbor_count_for_fleet(size) == expected


def test_policy_is_configurable_and_rounding_does_not_add_spurious_neighbor():
    assert neighbor_count_for_fleet(26, neighbor_fraction=0.28, min_neighbors=1) == 7
    assert neighbor_count_for_fleet(20, neighbor_fraction=0.5, min_neighbors=3) == 10
    assert neighbor_count_for_fleet(6, neighbor_fraction=1) == 5


@pytest.mark.parametrize("size", [0, -1, 20.5, True, "20", None])
def test_invalid_fleet_size_fails(size):
    with pytest.raises(ValueError, match="fleet_size"):
        neighbor_count_for_fleet(size)


@pytest.mark.parametrize(
    "fraction", [0, -0.2, 1.1, True, "0.2", None, float("nan"), float("inf")]
)
def test_invalid_fraction_fails(fraction):
    with pytest.raises(ValueError, match="neighbor_fraction"):
        neighbor_count_for_fleet(20, neighbor_fraction=fraction)


def test_missing_gps_does_not_reduce_requested_group_and_records_policy():
    positions = [(str(i), i * 10, 0) for i in range(9)]
    start = snapshot(positions)
    end = snapshot(positions, 31000)
    options = dict(comparison_group="fleet", leg_type="reach", fleet_size=20)
    complete = relative_gain_between_snapshots(start, end, **options)
    row = complete[0]
    assert row["relative_gain_status"] == "computed"
    assert row["relative_gain_requested_neighbors"] == 8
    assert len(row["relative_gain_neighbor_ids"]) == 8
    assert row["relative_gain_fleet_size"] == 20
    assert row["relative_gain_neighbor_fraction"] == 0.2
    assert row["relative_gain_min_neighbors"] == 8
    missing_start = relative_gain_between_snapshots(start[:-1], end, **options)[0]
    assert missing_start["relative_gain_requested_neighbors"] == 8
    assert missing_start["relative_gain_status"] == "insufficient_start_neighbors"
    missing_end = relative_gain_between_snapshots(start, end[:-1], **options)[0]
    assert missing_end["relative_gain_requested_neighbors"] == 8
    assert missing_end["relative_gain_status"] == "incomplete_end_cohort"
    assert missing_end["relative_gain_m"] is None


def test_single_boat_has_no_relative_label():
    result = relative_gain_between_snapshots(
        snapshot([("B", 100, 0)]),
        snapshot([("B", 120, 0)], 2000),
        comparison_group="fleet",
        leg_type="reach",
        fleet_size=1,
    )[0]
    assert result["relative_gain_requested_neighbors"] == 0
    assert result["relative_gain_status"] == "insufficient_start_neighbors"
    assert result["relative_gain_m"] is None


def test_declared_fleet_must_cover_union_of_observed_competitors():
    with pytest.raises(ValueError, match="exceed declared fleet_size"):
        relative_gain_between_snapshots(
            snapshot([("B", 100, 0), ("A", 110, 0)]),
            snapshot([("B", 120, 0), ("C", 130, 0)], 2000),
            comparison_group="fleet",
            leg_type="reach",
            fleet_size=2,
        )


@pytest.mark.parametrize(
    "field,value", [("race_id", "other"), ("route_id", "other"), ("leg_index", 1)]
)
def test_cross_context_comparisons_fail(field, value):
    start = snapshot([("B", 100, 0), ("A", 110, 0)])
    end = snapshot([("B", 120, 0), ("A", 130, 0)], 2000)
    for row in end:
        row[field] = value
    with pytest.raises(ValueError, match="race, route and leg"):
        gain(start, end)


@pytest.mark.parametrize("timestamp", [1000, 999])
def test_nonpositive_horizon_fails(timestamp):
    with pytest.raises(ValueError, match="later"):
        gain(snapshot([("B", 100, 0)]), snapshot([("B", 120, 0)], timestamp))


def test_empty_mixed_timestamps_and_duplicates_fail():
    start = snapshot([("B", 100, 0), ("A", 110, 0)])
    end = snapshot([("B", 120, 0), ("A", 130, 0)], 2000)
    for a, b in (([], end), (start, []), (start, end + [end[0]])):
        with pytest.raises(ValueError):
            gain(a, b)
    end[1]["timestamp_ms"] = 2100
    with pytest.raises(ValueError, match="exact timestamp"):
        gain(start, end)
