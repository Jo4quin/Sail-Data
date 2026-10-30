from copy import deepcopy

import pytest

from sail_data.control_estimation import (
    estimate_control_references,
    qualify_control_references,
    sample_control_passages,
)


def example():
    route = [
        dict(
            race_id="r",
            route_id="route",
            sequence="1",
            control_id="mark",
            positioned_item_ids="item",
        )
    ]
    rows, passings = [], []
    for boat in range(6):
        # Approach north then turn east at the mark. Different boats pass nearby.
        for timestamp, lat, lon in [
            (-15000, -0.001, 0),
            (-1000, 0, 0),
            (1000, 0, 0),
            (15000, 0, 0.001),
        ]:
            rows.append(
                dict(
                    race_id="r",
                    competitor_id=str(boat),
                    timestamp_ms=timestamp,
                    latitude_clean=lat + boat * 0.000001,
                    longitude_clean=lon,
                    source_record=len(rows) + 2,
                )
            )
        passings.append(
            dict(
                race_id="r",
                competitor_id=str(boat),
                sequence="1",
                control_id="mark",
                timestamp_unix_ms="0",
                source_record=boat + 2,
            )
        )
    return rows, route, passings


def test_passage_sampling_and_turn_are_traceable_without_mutating_telemetry():
    data = example()
    before = deepcopy(data)
    samples = sample_control_passages(*data)
    assert data == before
    assert all(s["sample_status"] == "available" for s in samples)
    assert samples[0]["telemetry_source_records"] == [3, 4]
    assert samples[0]["turn_deg"] == pytest.approx(90)
    assert samples[0]["turn_source_records"] == [2, 3, 4, 5]
    result = estimate_control_references(samples)[0]
    assert result["status"] == "candidate_for_review"
    assert result["boats"] == 6 and result["held_out_p90_m"] < 1
    assert result["latitude"] == pytest.approx(0.0000025)


def test_no_extrapolation_long_gaps_or_duplicate_passings():
    rows, route, passings = example()
    for r in rows:
        if r["competitor_id"] == "0" and r["timestamp_ms"] in (-1000, 1000):
            r["latitude_clean"] = None
    passings[1]["timestamp_unix_ms"] = "20000"
    rows = [
        r for r in rows if r["competitor_id"] != "2" or abs(r["timestamp_ms"]) == 15000
    ]
    passings += [{**passings[3], "source_record": 99}]
    samples = sample_control_passages(rows, route, passings)
    assert [s["sample_status"] for s in samples[:4]] == ["missing_position"] * 3 + [
        "ambiguous_passing"
    ]
    assert estimate_control_references(samples)[0]["status"] == "insufficient_boats"


def test_median_resists_one_bad_boat_but_spread_exposes_it():
    samples = sample_control_passages(*example())
    samples[-1]["latitude"] = 1
    result = estimate_control_references(samples)[0]
    assert result["latitude"] < 0.00001
    assert result["p90_radius_m"] > 100000
    assert result["held_out_p90_m"] > 100000


def test_antimeridian_center_and_line_are_not_invented_endpoints():
    samples = sample_control_passages(*example())
    for i, row in enumerate(samples):
        row["longitude"] = 179.999 if i % 2 else -179.999
        row["control_kind"] = "line_or_gate"
    result = estimate_control_references(samples)[0]
    assert abs(result["longitude"]) == pytest.approx(180)
    assert result["p90_radius_m"] < 120
    assert result["control_kind"] == "line_or_gate"
    assert "endpoints" not in result


def test_temporal_movement_blocks_an_otherwise_concentrated_reference():
    original = sample_control_passages(*example())[0]
    samples = [
        {
            **original,
            "competitor_id": str(i),
            "latitude": 0 if i < 4 else 0.0002,
            "passing_timestamp_ms": i * 1000,
        }
        for i in range(8)
    ]
    result = estimate_control_references(samples)[0]
    assert result["p90_radius_m"] < 20
    assert result["held_out_p90_m"] < 20
    assert result["temporal_center_shift_m"] > 20
    assert (
        qualify_control_references([result])[0]["selection_status"] == "temporal_shift"
    )
