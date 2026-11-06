import csv
import gzip
import json
from copy import deepcopy

import pytest

from sail_data.control_review import run_control_review
from sail_data.pipeline import process_race, run_pipeline


def race_inputs():
    race = {
        "race_id": "r",
        "route_id": "route",
        "race_start_utc": "1970-01-01T00:00:00Z",
        "tracking_start_utc": "1969-12-31T23:00:00Z",
    }
    rows, passings = [], []
    route = [
        dict(
            race_id="r",
            route_id="route",
            sequence=str(i),
            control_id=c,
            positioned_item_ids=c,
            source_record=i + 2,
        )
        for i, c in enumerate(["start", "mark", "finish"])
    ]
    for boat in ["a", "b", "c"]:
        for t in [-31000, -30000, 0, 1000, 2000]:
            rows.append(
                dict(
                    race_id="r",
                    competitor_id=boat,
                    timestamp_unix_ms=str(t),
                    latitude="0",
                    longitude=str(t / 1000 * 2 / 3.6 / 111195.0802335),
                    speed_kmh="10" if boat == "c" and t == 1000 else "2",
                    source_record=len(rows) + 2,
                )
            )
        for i, t in enumerate([0, 1000, 2000]):
            passings.append(
                dict(
                    race_id="r",
                    competitor_id=boat,
                    sequence=str(i),
                    control_id=route[i]["control_id"],
                    timestamp_unix_ms=str(t),
                    source_record=len(passings) + 2,
                )
            )
    return rows, race, route, passings


def test_integrated_crop_legs_and_high_reported_speed_without_gps_jump_is_preserved():
    inputs = race_inputs()
    before = deepcopy(inputs)
    kept, excluded, report = process_race(*inputs)
    assert inputs == before
    assert len(kept) == 12 and len(excluded) == 3
    assert all(r["timestamp_unix_ms"] == "-31000" for r in excluded)
    assert all(r["exclusion_reason"] == "before_prestart_window" for r in excluded)
    for row in kept:
        if row["seconds_from_start"] == -30:
            assert row["delta_t_ms"] is None and not row["interval_usable"]
    target = next(
        r for r in kept if r["competitor_id"] == "c" and r["timestamp_ms"] == 1000
    )
    assert target["leg_index"] == 1
    assert not target["speed_suspect"]
    assert target["speed_kmh"] == "10" and target["speed_kmh_clean"] == 10
    assert target["speed_quality"] == "observed"
    assert target["speed_reference_records"] == [15]
    assert target["gps_speed_kmh"] == pytest.approx(2)
    assert report["counts"]["gps_kinematics_available"] == 6
    assert report["counts"]["suspect_rows"] == 0
    assert not any(key.startswith("fleet_") for key in target)
    assert (
        report["counts"]["input_rows"]
        == report["counts"]["retained_rows"] + report["counts"]["excluded_rows"]
    )


@pytest.mark.parametrize(
    "start,reason",
    [
        ("", "missing_race_start"),
        ("bad", "invalid_race_start"),
        ("1970-01-01T00:00:00", "invalid_race_start"),
    ],
)
def test_missing_or_invalid_declared_start_does_not_fall_back_to_tracking(
    start, reason
):
    rows, race, route, visits = race_inputs()
    race["race_start_utc"] = start
    kept, excluded, report = process_race(rows, race, route, visits)
    assert not kept and len(excluded) == len(rows)
    assert {r["exclusion_reason"] for r in excluded} == {reason}
    assert report["counts"]["retained_rows"] == 0


def test_long_gap_excludes_only_that_participation_before_gps_review():
    rows, race, route, visits = race_inputs()
    rows.append({**rows[0], "timestamp_unix_ms": "72002001", "source_record": 100})
    kept, excluded, report = process_race(rows, race, route, visits)
    assert {r["competitor_id"] for r in kept} == {"b", "c"}
    assert sum(r["exclusion_reason"] == "gap_over_20h" for r in excluded) == 6
    assert not any(r["speed_suspect"] for r in kept)
    assert report["counts"]["excluded:gap_over_20h"] == 6


@pytest.fixture
def bronze(tmp_path):
    source = tmp_path / "bronze"
    source.mkdir()
    rows, race, route, visits = race_inputs()
    positions = [
        dict(
            race_id="r",
            positioned_item_id=c,
            timestamp_unix_ms="0",
            latitude="0",
            longitude=str(i * 0.01),
        )
        for i, c in enumerate(["start", "mark", "finish"])
    ]
    for name, data in [
        ("telemetry.csv.gz", rows),
        ("races.csv", [race]),
        ("routes.csv", route),
        ("control_passings.csv", visits),
        ("control_positions.csv.gz", positions),
    ]:
        data = [{k: v for k, v in row.items() if k != "source_record"} for row in data]
        opener = gzip.open if name.endswith(".gz") else open
        with opener(source / name, "wt", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
    (source / "manifest.json").write_text("{}", encoding="utf-8")
    return source


def test_pipeline_outputs_are_reproducible_and_sources_unchanged(bronze, tmp_path):
    before = {p.name: p.read_bytes() for p in bronze.iterdir()}
    first, second = tmp_path / "first", tmp_path / "second"
    report = run_pipeline(bronze, first)
    assert run_pipeline(bronze, second) == report
    assert before == {p.name: p.read_bytes() for p in bronze.iterdir()}
    for name in ("telemetry.csv.gz", "excluded.csv.gz", "report.json"):
        assert (first / name).read_bytes() == (second / name).read_bytes()
    with gzip.open(
        first / "telemetry.csv.gz", "rt", encoding="utf-8", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 12
    assert json.loads(rows[-2]["leg_passing_source_records"]) == [9, 10]
    assert rows[-2]["speed_kmh_clean"] == "10.0"
    assert float(rows[-2]["speed_mps"]) == pytest.approx(10 / 3.6)
    assert rows[-2]["timestamp_utc_normalized"] == "1970-01-01T00:00:01.000Z"
    assert rows[-2]["course_normalization_status"] == "missing"
    assert report["schema_version"] == "silver-partial-7-start-reference"
    initial = next(r for r in rows if r["leg_index"] == "0")
    assert initial["geometry_origin_source"] == "reported_at_start"
    assert initial["geometry_origin_reference_timestamp_ms"] == "0"
    assert rows[-2]["geometry_origin_reference_timestamp_ms"] == ""
    assert "normalization.py" in report["code_sha256"]
    assert report["totals"]["normalization_rows"] == 12
    assert report["totals"]["geometry:available"] == 6
    assert report["control_positions_totals"]["input_rows"] == 3
    assert "control_positions.csv.gz" in report["source_sha256"]
    assert "course_geometry.py" in report["code_sha256"]
    assert rows[-2]["geometry_status"] == "available"
    assert json.loads(rows[-2]["geometry_origin_source_records"]) == [3]
    assert not list(first.glob("*.partial"))


def test_empty_control_table_preserves_telemetry_with_missing_geometry(
    bronze, tmp_path
):
    path = bronze / "control_positions.csv.gz"
    with gzip.open(path, "rt", encoding="utf-8-sig") as stream:
        header = stream.readline()
    with gzip.open(path, "wt", encoding="utf-8") as stream:
        stream.write(header)
    report = run_pipeline(bronze, tmp_path / "no-controls")
    assert report["totals"]["retained_rows"] == 12
    assert report["totals"]["geometry:unavailable_control_geometry"] == 6


@pytest.mark.parametrize("control_race", ["r", "second"])
def test_missing_control_race_does_not_borrow_another_races_positions(
    bronze, tmp_path, control_race
):
    for name in (
        "races.csv",
        "routes.csv",
        "control_passings.csv",
        "telemetry.csv.gz",
        "control_positions.csv.gz",
    ):
        opener = gzip.open if name.endswith(".gz") else open
        with opener(bronze / name, "rt", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            headers, rows = reader.fieldnames, list(reader)
        if name == "control_positions.csv.gz":
            rows = [{**row, "race_id": control_race} for row in rows]
        else:
            rows += [{**row, "race_id": "second"} for row in rows]
        with opener(bronze / name, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
    report = run_pipeline(bronze, tmp_path / "two-races")
    assert report["totals"]["retained_rows"] == 24
    for race in report["races"]:
        status = (
            "available"
            if race["race_id"] == control_race
            else "unavailable_control_geometry"
        )
        assert race["counts"]["geometry:" + status] == 6


def test_unordered_trailing_control_block_fails_before_publishing_report(
    bronze, tmp_path
):
    path = bronze / "control_positions.csv.gz"
    with gzip.open(path, "at", encoding="utf-8") as stream:
        stream.write("unknown,mark,0,0,0\n")
    output = tmp_path / "invalid-controls"
    with pytest.raises(ValueError, match="Control race blocks"):
        run_pipeline(bronze, output)
    assert not (output / "report.json").exists()


def test_pipeline_refuses_overwrites_and_writes_inside_bronze(bronze, tmp_path):
    with pytest.raises(ValueError, match="outside bronze"):
        run_pipeline(bronze, bronze / "silver")
    with pytest.raises(FileExistsError):
        run_pipeline(bronze, tmp_path)
    with pytest.raises(ValueError, match="positive"):
        run_pipeline(bronze, tmp_path / "invalid", max_races=0)


def test_missing_start_still_writes_a_readable_empty_silver_table(bronze, tmp_path):
    path = bronze / "races.csv"
    path.write_text(
        path.read_text("utf-8-sig").replace("1970-01-01T00:00:00Z", ""),
        encoding="utf-8",
    )
    report = run_pipeline(bronze, tmp_path / "missing-start")
    assert report["totals"]["retained_rows"] == 0
    with gzip.open(
        tmp_path / "missing-start" / "telemetry.csv.gz", "rt", encoding="utf-8"
    ) as stream:
        reader = csv.DictReader(stream)
        assert "leg_index" in reader.fieldnames
        assert list(reader) == []


def test_control_review_reuses_verified_silver_and_is_reproducible(bronze, tmp_path):
    silver = tmp_path / "silver"
    run_pipeline(bronze, silver)
    a, b = tmp_path / "review-a", tmp_path / "review-b"
    first = run_control_review(bronze, silver, a, min_boats=3)
    assert run_control_review(bronze, silver, b, min_boats=3) == first
    assert (a / "report.json").read_bytes() == (b / "report.json").read_bytes()
    assert first["totals"]["available"] == 9
    assert len(first["races"][0]["estimates"]) == 3
    assert all(
        e["status"] == "candidate_for_review" for e in first["races"][0]["estimates"]
    )


def test_control_review_rejects_different_metadata_or_writing_into_source(
    bronze, tmp_path
):
    silver = tmp_path / "silver"
    run_pipeline(bronze, silver)
    with pytest.raises(ValueError, match="outside"):
        run_control_review(bronze, silver, silver / "review")
    with (bronze / "routes.csv").open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="does not match"):
        run_control_review(bronze, silver, tmp_path / "review")
