from copy import deepcopy

import pytest

from sail_data.leg_types import classify_leg_geometry


def classify(origin, destination, wind, **kwargs):
    return classify_leg_geometry(
        origin,
        destination,
        wind_from_deg=wind,
        upwind_max_deg=kwargs.get("upwind_max_deg", 60),
        downwind_min_deg=kwargs.get("downwind_min_deg", 120),
    )


@pytest.mark.parametrize(
    "wind,angle,kind",
    [
        (0, 0, "upwind"),
        (60, 60, "upwind"),
        (60.001, 60.001, "reach"),
        (90, 90, "reach"),
        (119.999, 119.999, "reach"),
        (120, 120, "downwind"),
        (180, 180, "downwind"),
        (270, 90, "reach"),
        (359, 1, "upwind"),
        (-1, 1, "upwind"),
        (360, 0, "upwind"),
    ],
)
def test_wind_from_convention_circular_angles_and_inclusive_limits(wind, angle, kind):
    result = classify([[0, 0]], [[0.01, 0]], wind)
    assert result["leg_type"] == kind
    assert result["leg_type_status"] == "classified"
    assert result["leg_wind_angle_deg"] == pytest.approx(angle)
    assert result["leg_type_wind_from_deg"] == wind % 360


def test_gate_and_start_use_centers_in_common_local_plane_and_preserve_inputs():
    origin = [[0, -0.002], [0, 0.002]]
    destination = [[0.01, -0.003], [0.01, 0.003]]
    before = deepcopy((origin, destination))
    result = classify(origin, destination, 0)
    assert result["leg_type"] == "upwind"
    assert min(result["leg_axis_deg"], 360 - result["leg_axis_deg"]) < 0.001
    assert (origin, destination) == before


def test_antimeridian_course_runs_east_and_thresholds_are_configurable():
    result = classify([[0, 179.99]], [[0, -179.99]], 90)
    assert result["leg_type"] == "upwind"
    assert result["leg_axis_deg"] == pytest.approx(90)
    changed = classify([[0, 0]], [[0.01, 0]], 55, upwind_max_deg=50)
    assert changed["leg_type"] == "reach"
    assert changed["leg_type_parameters"]["upwind_max_deg"] == 50


def test_agreed_defaults_are_recorded_and_match_explicit_configuration():
    result = classify_leg_geometry([[0, 0]], [[0.01, 0]], wind_from_deg=90)
    assert result == classify([[0, 0]], [[0.01, 0]], 90)
    assert result["leg_type_parameters"] == {
        "upwind_max_deg": 60,
        "downwind_min_deg": 120,
    }


@pytest.mark.parametrize(
    "points", [None, [], [[0]], [[91, 0]], [[0, 181]], [[True, 0]], [[float("nan"), 0]]]
)
def test_invalid_origin_or_destination_is_explicit(points):
    for origin, destination in ((points, [[0.01, 0]]), ([[0, 0]], points)):
        result = classify(origin, destination, 0)
        assert result["leg_type"] is None
        assert result["leg_type_status"] == "invalid_control_geometry"


def test_zero_length_leg_and_missing_wind_do_not_invent_a_type():
    assert classify([[0, 0]], [[0, 0]], 0)["leg_type_status"] == "zero_length_leg"
    result = classify([[0, 0]], [[0.01, 0]], None)
    assert result["leg_type_status"] == "missing_wind"
    assert result["leg_type"] is None
    assert result["leg_axis_deg"] == 0


@pytest.mark.parametrize("wind", [True, "north", float("nan"), float("inf")])
def test_invalid_wind_is_not_replaced_with_course_axis(wind):
    result = classify([[0, 0]], [[0.01, 0]], wind)
    assert result["leg_type"] is None
    assert result["leg_type_status"] == "invalid_wind"


@pytest.mark.parametrize(
    "a,b", [(0, 120), (60, 180), (120, 60), (60, 60), (True, 120), (60, float("nan"))]
)
def test_invalid_thresholds_fail(a, b):
    with pytest.raises(ValueError):
        classify([[0, 0]], [[0.01, 0]], 0, upwind_max_deg=a, downwind_min_deg=b)
