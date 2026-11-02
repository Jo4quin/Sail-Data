from copy import deepcopy

from sail_data.course_geometry import (
    add_course_features,
    build_control_tracks,
    resolve_control_identities,
)


def test_legacy_control_id_and_endpoint_are_not_missing_or_conflicting_buoys():
    route = [
        dict(
            race_id="r",
            route_id="route",
            sequence=str(i),
            control_id=f"c{i}",
            positioned_item_ids=f"p{i}a | p{i}b",
            source_record=i + 2,
        )
        for i in range(2)
    ]
    positions = [
        dict(
            race_id="r",
            positioned_item_id=f"c{i}",
            decoder_aux_value=str(j),
            timestamp_unix_ms="0",
            latitude=str(i * 0.01),
            longitude=str(j * 0.002),
            source_record=2 + i * 2 + j,
        )
        for i in range(2)
        for j in range(2)
    ]
    original = deepcopy(positions)
    resolved, counts = resolve_control_identities(positions, route)
    tracks = build_control_tracks(resolved, "r")
    rows = [
        dict(
            race_id="r",
            route_id="route",
            leg_index=0,
            leg_status="assigned",
            timestamp_ms=1000,
            latitude_clean=0.005,
            longitude_clean=0.001,
        )
    ]
    row = add_course_features(rows, route, tracks)[0]
    assert positions == original
    assert {r["positioned_item_id"] for r in resolved} == {"c0", "c1"}
    assert counts["control_id_and_endpoint"] == 4
    assert tracks["counts"].get("conflicting_control_positions_keys", 0) == 0
    assert row["geometry_status"] == "available"
    assert abs(row["leg_progress"] - 0.5) < 1e-6
    assert row["geometry_origin_source_records"] == [2, 3]


def test_direct_items_and_ambiguous_or_invalid_mapping_stay_explicit():
    route = [
        dict(race_id="r", control_id="c", positioned_item_ids="a | b", source_record=2)
    ]
    rows = [
        dict(race_id="r", positioned_item_id=key, decoder_aux_value=aux)
        for key, aux in [
            ("a", "0"),
            ("c", "1"),
            ("c", "2"),
            ("c", ""),
            ("unknown", "0"),
        ]
    ]
    resolved, _ = resolve_control_identities(rows, route)
    assert [r["resolved_positioned_item_id"] for r in resolved] == [
        "a",
        "b",
        None,
        None,
        None,
    ]
    ambiguous = route + [
        {**route[0], "positioned_item_ids": "b | a", "source_record": 3}
    ]
    resolved, _ = resolve_control_identities([rows[1]], ambiguous)
    assert resolved[0]["control_identity_status"] == "ambiguous_control_mapping"
