import csv
import gzip
import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta

import pytest

from sail_data.diagnostics import inspect_row, profile_race, run_diagnostic


def observation(timestamp=0, **changes):
    utc = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=timestamp)
    row = dict(
        event_id="event",
        race_id="race",
        competitor_id="boat",
        timestamp_utc=utc.isoformat(),
        timestamp_unix_ms=str(timestamp),
        latitude="-34",
        longitude="-58",
        speed_kmh="12",
        course_over_ground_deg="359",
        height_m="0",
        position_type="0",
        m_raw="",
    )
    row.update(changes)
    return row


def test_inspection_preserves_input_and_accepts_signed_course():
    row = observation(course_over_ground_deg="-358.9", speed_kmh="1243.8")
    before = deepcopy(row)
    values, issues = inspect_row(row)
    assert row == before
    assert values["course_over_ground_deg"] == -358.9
    assert values["speed_kmh"] == 1243.8
    assert issues == ["missing:m_raw"]  # Optional opaque field, not a rejection.


@pytest.mark.parametrize(
    "field,value,issue",
    [
        ("latitude", "91", "out_of_range:latitude"),
        ("longitude", "-181", "out_of_range:longitude"),
        ("latitude", "NaN", "invalid_number:latitude"),
        ("speed_kmh", "inf", "invalid_number:speed_kmh"),
        ("speed_kmh", "-1", "negative_speed"),
        ("course_over_ground_deg", "north", "invalid_number:course_over_ground_deg"),
        ("latitude", "", "missing:latitude"),
        ("competitor_id", " ", "missing:competitor_id"),
        ("position_type", "1.5", "invalid_number:position_type"),
        ("timestamp_unix_ms", "1.0", "invalid_integer:timestamp_unix_ms"),
        ("timestamp_unix_ms", "1", "timestamp_representations_disagree"),
        ("timestamp_utc", "1970-01-01T00:00:00", "invalid_datetime:timestamp_utc"),
    ],
)
def test_invalid_values(field, value, issue):
    _, issues = inspect_row(observation(**{field: value}))
    assert issue in issues


@pytest.mark.parametrize("latitude,longitude", [("-90", "-180"), ("90", "180")])
def test_coordinate_boundaries(latitude, longitude):
    _, issues = inspect_row(observation(latitude=latitude, longitude=longitude))
    assert issues == ["missing:m_raw"]


def test_duplicates_classify_entire_key_even_when_nonadjacent():
    a = observation()
    b = observation(latitude="-35")
    rows = [a, observation(1000), b, b, observation(1000)]
    profile = profile_race(enumerate(rows, 2))[0]
    assert profile["conflicting_duplicate_keys"] == 1
    assert profile["conflicting_duplicate_rows"] == 3  # A, B, B all belong to conflict.
    assert profile["identical_duplicate_keys"] == 1
    assert profile["identical_duplicate_extra_rows"] == 1
    assert profile["duplicate_examples"][0]["first_source_record"] == 2


def test_intervals_preserve_order_and_do_not_bridge_missing_times_or_boats():
    rows = [
        observation(1000),
        observation(2000),
        observation(1500),
        observation(timestamp_unix_ms=""),
        observation(9000),
        observation(9100, competitor_id="other"),
        observation(10000),
        observation(100000),
    ]
    first, other = profile_race(enumerate(rows, 2))
    assert first["positive_source_interval_ms"] == {1000: 2, 90000: 1}
    assert first["issue_counts"]["time_reversal"] == 1
    assert other["positive_source_interval_ms"] == {}
    assert first["issue_examples"]["time_reversal"] == [4]


def test_profile_refuses_mixed_races():
    with pytest.raises(ValueError, match="single race"):
        profile_race(enumerate([observation(), observation(race_id="other")], 2))


def test_malformed_record_fails_explicitly():
    with pytest.raises(ValueError, match="Malformed CSV record 2"):
        profile_race([(2, {**observation(), "latitude": None})])


@pytest.fixture
def bronze(tmp_path):
    source = tmp_path / "bronze"
    source.mkdir()
    for name in ("manifest.json", "quality_report.json"):
        (source / name).write_text("{}", encoding="utf-8")
    (source / "data_dictionary.csv").write_text("file,column\n", encoding="utf-8")
    rows = [observation(), observation(1000), observation(race_id="second")]
    with gzip.open(
        source / "telemetry.csv.gz", "wt", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    return source


def test_runner_subset_full_reproducibility_and_bronze_unchanged(bronze, tmp_path):
    before = {p.name: p.read_bytes() for p in bronze.iterdir()}
    subset = run_diagnostic(bronze, tmp_path / "subset", max_races=1)
    assert (subset["races"], subset["rows_examined"]) == (1, 2)
    full = run_diagnostic(bronze, tmp_path / "full")
    repeated = run_diagnostic(bronze, tmp_path / "repeated")
    assert full == repeated
    assert (full["races"], full["rows_examined"]) == (2, 3)
    assert full["rows_modified"] == full["rows_excluded"] == 0
    assert full["profiles"][1]["positive_source_interval_ms"] == {}
    assert before == {p.name: p.read_bytes() for p in bronze.iterdir()}
    saved = json.loads((tmp_path / "full" / "diagnostic.json").read_text("utf-8"))
    assert saved["source_sha256"] == full["source_sha256"]


def test_runner_refuses_bronze_and_existing_output(bronze, tmp_path):
    with pytest.raises(ValueError, match="outside bronze"):
        run_diagnostic(bronze, bronze / "report")
    with pytest.raises(FileExistsError):
        run_diagnostic(bronze, tmp_path)
    with pytest.raises(ValueError, match="positive"):
        run_diagnostic(bronze, tmp_path / "invalid", max_races=0)


def test_noncontiguous_races_fail_instead_of_missing_duplicates(bronze, tmp_path):
    with gzip.open(
        bronze / "telemetry.csv.gz", "at", encoding="utf-8", newline=""
    ) as stream:
        csv.DictWriter(stream, fieldnames=observation()).writerow(observation())
    with pytest.raises(ValueError, match="Noncontiguous"):
        run_diagnostic(bronze, tmp_path / "failed")
    assert not (tmp_path / "failed" / "diagnostic.json").exists()
