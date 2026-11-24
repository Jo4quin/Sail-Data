"""Promotion on new championships and alignment with the replay's closed window."""

import json

import pytest

from experiments.predictor import pipeline
from experiments.predictor.features import BASE_FEATURES, WIND_FEATURES
from experiments.predictor.pipeline import (
    initial_state,
    plan_update,
    review_candidate,
    write_predictions,
)


def fixtures():
    state = initial_state()
    state.update(seenEvents=["old-a", "old-b"], lastDate="2026-01-10")
    entries = [
        {"id": f"{event}-{i}", "eventId": event, "date": f"2026-01-{day}"}
        for event, day, count in [
            ("late-upload", "04", 1),
            ("old-a", "05", 3),
            ("old-b", "10", 2),
            ("new-a", "15", 3),
            ("new-b", "20", 2),
        ]
        for i in range(count)
    ]
    return state, entries


@pytest.mark.parametrize("newline", [b"\n", b"\r\n"], ids=["LF", "CRLF"])
def test_initial_model_hash_is_portable(tmp_path, monkeypatch, newline):
    for name in ("report.json", pipeline.SEED_REPORT, pipeline.SEED_MODEL):
        data = (pipeline.RESULTS / name).read_bytes().replace(b"\r\n", b"\n")
        (tmp_path / name).write_bytes(data.replace(b"\n", newline))
    monkeypatch.setattr(pipeline, "RESULTS", tmp_path)

    assert initial_state()["modelName"] == "gradient_boosting"
    with (tmp_path / pipeline.SEED_MODEL).open("ab") as stream:
        stream.write(b" ")
    with pytest.raises(ValueError, match="no coincide"):
        initial_state()


def test_update_waits_for_five_races_from_two_new_championships():
    state, entries = fixtures()
    assert plan_update(entries[:-1], state)[1] == {}
    assignment, groups = plan_update(entries, state)
    assert groups["test"] == ["new-a", "new-b"]
    assert assignment["late-upload-0"] != "test"
    assert assignment["old-b-0"] == "validation"


@pytest.mark.parametrize("accept", [True, False])
def test_fit_can_promote_or_keep_model_using_unseen_races(tmp_path, accept):
    state, entries = fixtures()
    assignment, groups = plan_update(entries, state)
    rows = [
        dict(
            partition=assignment[r["id"]],
            race_id=r["id"],
            event_id=r["eventId"],
            boat_id="boat",
            decision_ms=i * 30000,
            label_end_ms=(i + 1) * 30000,
            target_gain_m=2 * i if accept or assignment[r["id"]] != "test" else 0,
            features={
                name: 0 if name == "relative_fleet_vmg_mps" else i
                for name in BASE_FEATURES + WIND_FEATURES
            },
        )
        for r in entries
        for i in range(-5, 6)
    ]
    updated, review = review_candidate(rows, entries, groups, state, tmp_path)
    assert review["decision"] == ("promoted" if accept else "retained")
    assert (updated["modelId"] != state["modelId"]) == accept
    assert plan_update(entries, updated)[1] == {}

    item = rows[10]
    race = item["race_id"]
    hashes = write_predictions(
        tmp_path,
        [item],
        {"session_sha256": {race: "session-hash"}},
        updated["model"],
        updated["modelId"],
    )
    assert hashes[race]["sessionSha256"] == "session-hash"
    assert hashes[race]["windows"] == 1
    prediction = json.loads((tmp_path / f"{race}.predictions.json").read_bytes())
    assert set(prediction["boats"]["boat"]) == {str(item["label_end_ms"])}
    assert prediction["modelId"] == updated["modelId"]
    provenance = {"races": {race: {"scheduled_labels": 2}}}
    monitor = pipeline.monitoring(entries, provenance, hashes, updated, review, "today")
    assert monitor["lastEvaluation"]["decision"] == review["decision"]
    assert monitor["lastEvaluation"]["candidateMaeM"] == review["candidate_mae_m"]
    assert monitor["races"][race] == {
        "labeled": 2,
        "predicted": 1,
        "maeM": hashes[race]["maeM"],
    }
    next_monitor = pipeline.monitoring(
        entries,
        provenance,
        hashes,
        {**updated, "monitor": monitor},
        {"decision": "waiting_for_new_races"},
        "tomorrow",
    )
    assert next_monitor["lastEvaluation"] == monitor["lastEvaluation"]


def test_refresh_records_failure_without_replacing_active_model(tmp_path, monkeypatch):
    catalog = {
        "generation": "123",
        "races": [
            {
                "id": "race",
                "status": "analysis_ready",
                "eventId": "test",
                "date": "2026-01-01",
            }
        ],
    }
    pipeline.write_json(tmp_path / "catalog.json", catalog)
    generation = tmp_path / "library" / "123"
    generation.mkdir(parents=True)
    pipeline.write_json(
        generation / "report.json",
        {"source_sha256": {}, "races": {"race": {"session_sha256": "sha"}}},
    )
    directory = tmp_path / "predictor"
    directory.mkdir()
    pointer = directory / "current.json"
    pipeline.write_json(pointer, initial_state())
    previous = pointer.read_bytes()

    def fail(*args, **kwargs):
        raise ValueError("datos de prueba inutilizables")

    monkeypatch.setattr(pipeline, "prepare", fail)
    with pytest.raises(ValueError, match="datos de prueba"):
        pipeline.refresh(tmp_path)
    assert pointer.read_bytes() == previous
    failure = json.loads((directory / "last-failure.json").read_bytes())
    assert failure["generation"] == "123"
    assert failure["error"] == "datos de prueba inutilizables"


@pytest.mark.parametrize("previous", ["missing", "corrupt", "legacy_model"])
def test_refresh_republishes_predictions_when_required(tmp_path, monkeypatch, previous):
    race_ids = ("race-a", "race-b")
    entries = [
        dict(id=race_id, status="analysis_ready", eventId="old", date="2026-01-01")
        for race_id in race_ids
    ]
    pipeline.write_json(
        tmp_path / "catalog.json", dict(generation="123", races=entries)
    )
    generation = tmp_path / "library" / "123"
    generation.mkdir(parents=True)
    session_hashes = {race_id: f"session-{race_id}" for race_id in race_ids}
    pipeline.write_json(
        generation / "report.json",
        {
            "source_sha256": {},
            "races": {
                race_id: {"session_sha256": sha}
                for race_id, sha in session_hashes.items()
            },
        },
    )

    model = initial_state()["model"]
    records = [
        dict(
            race_id=race_id,
            boat_id="boat",
            label_end_ms=30000,
            target_gain_m=0.0,
            features={name: 0.0 for name in model["features"]},
        )
        for race_id in race_ids
    ]
    provenance = {
        "session_sha256": session_hashes,
        "races": {race_id: {"scheduled_labels": 1} for race_id in race_ids},
    }
    monkeypatch.setattr(
        pipeline, "prepare", lambda *args, **kwargs: (records, provenance)
    )

    first = pipeline.refresh(tmp_path)
    assert pipeline.refresh(tmp_path)["run"] == first["run"]

    runs = tmp_path / "predictor" / "runs"
    damaged = runs / first["run"] / "race-b.predictions.json"
    if previous == "missing":
        damaged.unlink()
    elif previous == "corrupt":
        damaged.write_bytes(b"{}")
    else:
        legacy_model = pipeline.RESULTS / "gps_wind_model.json"
        legacy = {
            **first,
            "modelId": pipeline.digest(legacy_model),
            "modelName": "gps_wind",
            "model": json.loads(legacy_model.read_bytes()),
            "seenEvents": ["already-reviewed"],
            "lastDate": "2028-01-01",
        }
        del legacy["seedModelId"]
        pipeline.write_json(tmp_path / "predictor/current.json", legacy)

    repaired = pipeline.refresh(tmp_path)
    assert repaired["run"] != first["run"]
    assert repaired["modelId"] == first["modelId"]
    assert (
        repaired["modelName"] == repaired["monitor"]["modelName"] == "gradient_boosting"
    )
    if previous == "legacy_model":
        assert "already-reviewed" in repaired["seenEvents"]
        assert repaired["lastDate"] == "2028-01-01"
    regenerated = runs / repaired["run"] / "race-b.predictions.json"
    assert pipeline.digest(regenerated) == repaired["races"]["race-b"]["sha256"]
