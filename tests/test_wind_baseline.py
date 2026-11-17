import csv
import gzip
from copy import deepcopy

import pytest

from sail_data.wind_baseline import _race_rows, replay_baseline, run_pilot


def snapshot(timestamp, headings, index=0, destination=(0.01, 0)):
    return [
        dict(
            race_id="race",
            route_id="route",
            competitor_id=f"{index}-{i}",
            timestamp_ms=timestamp,
            leg_index=index,
            leg_status="assigned",
            geometry_status="available",
            geometry_origin_points=[[0, 0]],
            geometry_destination_points=[list(destination)],
            latitude_clean=0.001,
            longitude_clean=0.001,
            gps_course_deg=heading,
            gps_speed_mps=2,
            interval_usable=True,
            gps_uses_reconstructed_positions=False,
        )
        for i, heading in enumerate(headings)
    ]


def replay(rows, expected=None):
    return replay_baseline(
        rows,
        comparison_group="fleet",
        reference_upwind_leg=0,
        expected_types={0: "upwind", 1: "reach"} if expected is None else expected,
    )


def test_baseline_records_circular_changes_support_and_hold_ages_without_mutation():
    rows = (
        snapshot(1000, [319, 39])
        + snapshot(2000, [321, 41])
        + snapshot(3000, [300])
        + snapshot(8000, [290])
    )
    original = deepcopy(rows)
    summary, timeline = replay(rows)
    assert rows == original
    assert summary["wind_sources"] == {"estimated_tack_bisector": 2, "held_previous": 2}
    assert summary["bisector_support_boats"]["median"] == 2
    assert timeline[1]["ins_change_deg"] == pytest.approx(2)
    assert timeline[1]["wind"]["avg_wind_from_deg"] == pytest.approx(0)
    assert timeline[-1]["wind"]["used_boats"] == 0
    assert summary["hold_episodes"] == [
        dict(
            first_held_timestamp_ms=3000,
            last_held_timestamp_ms=8000,
            samples=2,
            last_evaluated_wind_age_s=6,
            next_nonheld_timestamp_ms=None,
        )
    ]


def test_reviewed_labels_score_output_without_forcing_it_or_changing_wind():
    rows = snapshot(1000, [320, 40]) + snapshot(1000, [90], 1, (0, 0.01))
    summary, actual = replay(rows)
    wrong_summary, wrong = replay(rows, {0: "downwind", 1: "downwind"})
    assert summary["incorrect_classified_rows"] == 0
    assert wrong_summary["incorrect_classified_rows"] == 3
    assert wrong[0]["wind"] == actual[0]["wind"]
    assert wrong[0]["legs"] == actual[0]["legs"]


def test_replay_requires_reviewed_leg_and_nonempty_data():
    with pytest.raises(ValueError, match="No reviewed type"):
        replay(snapshot(1000, [320, 40]), {})
    with pytest.raises(ValueError, match="No records"):
        replay([])


def test_race_reader_preserves_original_csv_references(tmp_path):
    path = tmp_path / "telemetry.csv.gz"
    with gzip.open(path, "wt", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerows(
            [
                ("race_id", "competitor_id"),
                ("other", "a"),
                ("race", "b"),
                ("race", "c"),
                ("later", "d"),
            ]
        )
    assert [r["source_record"] for r in _race_rows(path, "race")] == [3, 4]
    with pytest.raises(ValueError, match="absent"):
        _race_rows(path, "absent")


def test_pilot_does_not_overwrite_source_or_existing_results(tmp_path):
    with pytest.raises(ValueError, match="outside"):
        run_pilot(tmp_path, tmp_path / "results")
    with pytest.raises(FileExistsError):
        run_pilot(tmp_path / "data", tmp_path)
