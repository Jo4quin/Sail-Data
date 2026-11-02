from copy import deepcopy

import pytest

from sail_data.ranking import rank_leg_snapshot, rank_upwind_snapshot
from sail_data.wind import estimate_upwind_wind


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


def test_wrapper_does_not_rank_without_two_tacks_and_handles_no_geometry():
    rows = samples([315] * 6)
    result = rank_upwind_snapshot(rows, comparison_group="fleet")
    assert all(r["leg_rank"] is None for r in result["rows"])
    assert result["wind"]["status"] == "insufficient_tack_support"
    for row in rows:
        row["geometry_status"] = "unavailable_control_geometry"
    result = rank_upwind_snapshot(rows, comparison_group="fleet")
    assert result["wind"]["status"] == "missing_upwind_axis"
    assert result["wind"]["snapshot_boats"] == 6
    assert result["wind"]["input_boats"] == 0
    assert all(r["rank_status"] == "unavailable_geometry" for r in result["rows"])
