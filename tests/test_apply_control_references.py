from copy import deepcopy

import pytest

from sail_data.control_estimation import qualify_control_references
from sail_data.course_geometry import add_course_features, build_control_tracks
from sail_data.gps import distance_and_bearing
from sail_data.pipeline import process_race


def candidate(sequence=1, **changes):
    return dict(
        dict(
            race_id="r",
            route_id="route",
            sequence=sequence,
            control_id=f"c{sequence}",
            control_kind="point",
            status="candidate_for_review",
            boats=10,
            latitude=0.0,
            longitude=0.01 * sequence,
            p90_radius_m=5.0,
            held_out_p90_m=6.0,
            temporal_center_shift_m=2.0,
            telemetry_source_records=[201, 202],
            passing_source_records=[30, 31],
        ),
        **changes,
    )


def geometry_inputs(longitude="0.0001"):
    route = [
        dict(
            race_id="r",
            route_id="route",
            sequence=str(i),
            control_id=f"c{i}",
            positioned_item_ids=f"p{i}",
            source_record=i + 2,
        )
        for i in range(2)
    ]
    positions = [
        dict(
            race_id="r",
            positioned_item_id=f"p{i}",
            source_record=i + 2,
            timestamp_unix_ms="0",
            latitude="0",
            longitude="0" if i == 0 else longitude,
        )
        for i in range(2)
    ]
    rows = [
        dict(
            race_id="r",
            route_id="route",
            leg_index=0,
            leg_status="assigned",
            timestamp_ms=1000,
            latitude_clean=0.0,
            longitude_clean=0.005,
            source_record=10,
        )
    ]
    return rows, route, positions


@pytest.mark.parametrize(
    "changes,status",
    [
        ({}, "eligible"),
        (
            {"p90_radius_m": 20, "held_out_p90_m": 20, "temporal_center_shift_m": 20},
            "eligible",
        ),
        ({"p90_radius_m": 20.1}, "dispersed_passages"),
        ({"held_out_p90_m": 20.1}, "dispersed_passages"),
        ({"temporal_center_shift_m": 20.1}, "temporal_shift"),
        ({"boats": 4}, "insufficient_support"),
        ({"control_kind": "line_or_gate"}, "line_or_gate_preserved"),
        ({"p90_radius_m": float("nan")}, "invalid_reference"),
    ],
)
def test_reference_eligibility_is_explicit(changes, status):
    row = qualify_control_references([candidate(**changes)])[0]
    assert row["selection_status"] == status
    assert row["reference_id"] == "r/route/1"


def test_disagreeing_report_is_preserved_but_features_use_the_estimate():
    data = geometry_inputs()
    before = deepcopy(data)
    rows, route, positions = data
    refs = qualify_control_references([candidate()])
    row = add_course_features(
        rows, route, build_control_tracks(positions, "r"), control_references=refs
    )[0]
    assert data == before
    assert row["leg_progress"] == pytest.approx(0.5)
    assert row["leg_length_m"] == pytest.approx(1111.9508, abs=0.001)
    assert row["geometry_destination_source"] == "estimated_passages"
    assert row["geometry_destination_decision"] == "reported_disagrees"
    assert row["geometry_destination_reported_points"] == [(0, 0.0001)]
    assert row["geometry_destination_reported_source_records"] == [3]
    assert row["geometry_destination_source_records"] == []
    assert row["geometry_destination_age_s"] is None
    assert row["geometry_destination_reference_id"] == "r/route/1"
    assert row["geometry_origin_source"] == "reported"
    assert row["geometry_uses_estimated_controls"]


def test_healthy_report_at_the_exact_discrepancy_limit_is_not_replaced():
    rows, route, positions = geometry_inputs("0.01")
    refs = qualify_control_references([candidate(longitude=0.0101)])
    refs[0]["replacement_distance_m"] = distance_and_bearing((0, 0.01), (0, 0.0101))[0]
    row = add_course_features(
        rows, route, build_control_tracks(positions, "r"), control_references=refs
    )[0]
    assert row["geometry_destination_source"] == "reported"
    assert row["geometry_destination_decision"] == "reported_consistent"
    assert row["geometry_destination_points"] == [(0, 0.01)]


def test_missing_point_can_be_estimated_but_dispersed_reference_cannot_fill_it():
    rows, route, positions = geometry_inputs()
    tracks = build_control_tracks(positions[:1], "r")
    for spread, source in [(5, "estimated_passages"), (100, "unavailable")]:
        refs = qualify_control_references([candidate(p90_radius_m=spread)])
        row = add_course_features(rows, route, tracks, control_references=refs)[0]
        assert row["geometry_destination_source"] == source
        assert (
            row["geometry_destination_reported_status"] == "no_prior_control_position"
        )
        assert (row["leg_progress"] is None) == (spread == 100)


def test_gate_endpoints_are_preserved_even_with_an_eligible_point_candidate():
    rows, route, positions = geometry_inputs()
    route[-1]["positioned_item_ids"] = "p1 | second-end"
    positions.append(
        {
            **positions[-1],
            "positioned_item_id": "second-end",
            "longitude": "0.0002",
            "source_record": 4,
        }
    )
    row = add_course_features(
        rows,
        route,
        build_control_tracks(positions, "r"),
        control_references=qualify_control_references([candidate()]),
    )[0]
    assert row["geometry_destination_source"] == "reported"
    assert len(row["geometry_destination_points"]) == 2
    assert not row["geometry_uses_estimated_controls"]


def test_reference_is_scoped_by_visit_and_rejects_other_races():
    rows, route, positions = geometry_inputs()
    row = add_course_features(
        rows,
        route,
        build_control_tracks(positions, "r"),
        control_references=qualify_control_references([candidate(sequence=2)]),
    )[0]
    assert not row["geometry_uses_estimated_controls"]
    with pytest.raises(ValueError, match="another race"):
        add_course_features(
            rows,
            route,
            build_control_tracks(positions, "r"),
            control_references=qualify_control_references([candidate(race_id="other")]),
        )


def test_pipeline_estimates_from_all_valid_boats_before_recalculating_geometry():
    _, route, positions = geometry_inputs("0.00001")
    rows, passings = [], []
    for boat in range(6):
        for time in range(0, 8001, 2000):
            rows.append(
                dict(
                    race_id="r",
                    competitor_id=str(boat),
                    timestamp_unix_ms=str(time),
                    latitude="0",
                    longitude=str(time / 8000 * 0.0002),
                    speed_kmh="10",
                    source_record=len(rows) + 2,
                )
            )
        for seq, time in [(0, 0), (1, 8000 if boat != 5 else -1)]:
            passings.append(
                dict(
                    race_id="r",
                    competitor_id=str(boat),
                    sequence=str(seq),
                    control_id=f"c{seq}",
                    timestamp_unix_ms=str(time),
                    source_record=len(passings) + 2,
                )
            )
    race = dict(race_id="r", route_id="route", race_start_utc="1970-01-01T00:00:00Z")
    kept, excluded, report = process_race(
        rows, race, route, passings, control_positions=positions
    )
    assert len(kept) == 30 and not excluded
    assert all(r["boats"] == 5 for r in report["control_references"])
    assert report["counts"]["geometry_estimated_rows"] == 20
    mid = next(
        r for r in kept if r["competitor_id"] == "0" and r["timestamp_ms"] == 4000
    )
    assert mid["leg_progress"] == pytest.approx(0.5)
    assert mid["speed_kmh_clean"] == 10
    assert mid["longitude"] == "0.0001"
    assert mid["geometry_destination_source"] == "estimated_passages"
