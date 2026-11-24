"""Refresh the 30 s model and publish its expectations for the local replay."""

import argparse
import errno
import hashlib
import json
import os
import sys
import time
from collections import defaultdict
from contextlib import contextmanager
from datetime import UTC, datetime
from itertools import chain
from pathlib import Path
from uuid import uuid4

from experiments.predictor.boosting import BOOSTING_NAME
from experiments.predictor.run import (
    ROOT,
    digest,
    evaluate,
    library_snapshot,
    predict_saved,
    prepare,
    train,
    write_json,
)

MIN_NEW_RACES = 5
MIN_NEW_EVENTS = 2
RESULTS = Path(__file__).with_name("results")
SEED_REPORT = "gradient_boosting_report.json"
SEED_MODEL = BOOSTING_NAME + "_model.json"


def initial_state():
    # Existing Windows checkouts can retain CRLF from before Git pinned LF.
    historical_bytes = (RESULTS / "report.json").read_bytes().replace(b"\r\n", b"\n")
    seed_report = json.loads((RESULTS / SEED_REPORT).read_bytes())
    model_bytes = (RESULTS / SEED_MODEL).read_bytes().replace(b"\r\n", b"\n")
    model_id = hashlib.sha256(model_bytes).hexdigest()
    if (
        model_id != seed_report["artifact_sha256"][SEED_MODEL]
        or hashlib.sha256(historical_bytes).hexdigest()
        != seed_report["reference_report_sha256"]
    ):
        raise ValueError(
            "El artefacto del predictor inicial no coincide con su informe"
        )
    provenance = json.loads(historical_bytes)["provenance"]
    last_ms = max(
        race["axis"]["available_at_ms"]
        for race in provenance["races"].values()
        if "axis" in race
    )
    return dict(
        modelId=model_id,
        seedModelId=model_id,
        modelName=BOOSTING_NAME,
        model=json.loads(model_bytes),
        seenEvents=sorted(chain.from_iterable(provenance["split"].values())),
        lastDate=datetime.fromtimestamp(last_ms / 1000, UTC).date().isoformat(),
    )


def event_dates(entries):
    dates = defaultdict(list)
    for race in entries:
        dates[race["eventId"]].append(race["date"])
    return dates


def pending_events(dates, state):
    seen = set(state["seenEvents"])
    cutoff = max([state["lastDate"], *(max(dates[e]) for e in seen & dates.keys())])
    return {e for e, days in dates.items() if e not in seen and min(days) > cutoff}


def plan_update(entries, state):
    """Reserve only new, later championships for the next promotion decision."""
    dates = event_dates(entries)
    ordered = sorted(dates, key=lambda event: (max(dates[event]), event))
    pending = pending_events(dates, state)
    test = [e for e in ordered if e in pending]
    test_races = sum(len(dates[e]) for e in test)
    assignment = {r["id"]: "replay" for r in entries}
    if len(test) < MIN_NEW_EVENTS or test_races < MIN_NEW_RACES:
        return assignment, {}
    first_test_date = min(min(dates[e]) for e in test)
    historical = [e for e in ordered if max(dates[e]) < first_test_date]
    if len(historical) < 2:
        return assignment, {}

    boundary = max(1, int(len(historical) * 0.75))
    validation_date = min(min(dates[e]) for e in historical[boundary:])
    fit = [e for e in historical[:boundary] if max(dates[e]) < validation_date]
    if not fit:
        return assignment, {}
    groups = dict(train=fit, validation=historical[boundary:], test=test)
    by_event = {e: part for part, events in groups.items() for e in events}
    assignment.update({r["id"]: by_event.get(r["eventId"], "replay") for r in entries})
    return assignment, groups


def review_candidate(records, entries, groups, state, output):
    if not groups:
        return state, {"decision": "waiting_for_new_races"}
    test = [row for row in records if row["partition"] == "test"]
    if (
        len({row["race_id"] for row in test}) < MIN_NEW_RACES
        or len({row["event_id"] for row in test}) < MIN_NEW_EVENTS
        or any(
            len({row["race_id"] for row in records if row["partition"] == part}) < 2
            for part in ("train", "validation")
        )
    ):
        return state, {"decision": "insufficient_usable_races"}

    result = train(records, output)
    selected = result["selected_by_validation"]
    reports = result["models"]
    active = evaluate(
        test, [predict_saved(state["model"], row["features"]) for row in test]
    )
    candidate_mae = reports[selected]["test"]["macro_race_mae_m"]
    benchmarks = {
        name: reports[name]["test"]["macro_race_mae_m"]
        for name in ("train_mean", "damped_relative_vmg", "zero")
    }
    benchmarks["active"] = active["macro_race_mae_m"]
    # Record championships even after a rejection so the gate stays out of sample.
    state = {
        **state,
        "seenEvents": sorted(set(state["seenEvents"]).union(*groups.values())),
        "lastDate": max(r["date"] for r in entries if r["eventId"] in groups["test"]),
    }
    promoted = candidate_mae < min(benchmarks.values())
    if promoted:
        model_path = output / (selected + "_model.json")
        state.update(
            modelId=digest(model_path),
            modelName=selected,
            model=json.loads(model_path.read_bytes()),
        )
    return state, {
        "decision": "promoted" if promoted else "retained",
        "candidate": selected,
        "candidate_mae_m": candidate_mae,
        "benchmarks_mae_m": benchmarks,
        "evaluation": result,
    }


def write_predictions(output, records, provenance, model, model_id):
    predictions = defaultdict(lambda: defaultdict(dict))
    absolute_error = defaultdict(float)
    for row in records:
        race_id = row["race_id"]
        estimate = round(predict_saved(model, row["features"]), 6)
        predictions[race_id][row["boat_id"]][row["label_end_ms"]] = estimate
        absolute_error[race_id] += abs(row["target_gain_m"] - estimate)
    hashes = {}
    for race_id, boats in predictions.items():
        path = output / f"{race_id}.predictions.json"
        write_json(
            path,
            dict(
                schemaVersion=1,
                raceId=race_id,
                modelId=model_id,
                horizonSeconds=30,
                boats=boats,
            ),
        )
        windows = sum(len(estimates) for estimates in boats.values())
        hashes[race_id] = dict(
            sha256=digest(path),
            sessionSha256=provenance["session_sha256"][race_id],
            windows=windows,
            maeM=absolute_error[race_id] / windows,
        )
    return hashes


def monitoring(entries, provenance, races, state, review, updated_at):
    pending = pending_events(event_dates(entries), state)
    pending_usable = [
        r for r in entries if r["eventId"] in pending and r["id"] in races
    ]
    last_evaluation = state.get("monitor", {}).get("lastEvaluation")
    if "evaluation" in review:
        last_evaluation = dict(
            at=updated_at,
            decision=review["decision"],
            candidate=review["candidate"],
            candidateMaeM=review["candidate_mae_m"],
            benchmarksMaeM=review["benchmarks_mae_m"],
            **review["evaluation"]["partitions"]["test"],
        )
    return dict(
        schemaVersion=1,
        modelName=state["modelName"],
        updatedAt=updated_at,
        decision=review["decision"],
        lastEvaluation=last_evaluation,
        pendingRaces=len(pending_usable),
        pendingEvents=len({r["eventId"] for r in pending_usable}),
        minRaces=MIN_NEW_RACES,
        minEvents=MIN_NEW_EVENTS,
        races={
            r["id"]: dict(
                labeled=provenance["races"].get(r["id"], {}).get("scheduled_labels", 0),
                predicted=races.get(r["id"], {}).get("windows", 0),
                maeM=races.get(r["id"], {}).get("maeM"),
            )
            for r in entries
        },
    )


@contextmanager
def publish_lock(directory):
    """Release the lock even when the publishing process is interrupted."""
    with (directory / ".publish.lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt

            stream.seek(0)
            while True:
                try:
                    msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError as error:
                    if error.errno not in (errno.EACCES, errno.EDEADLK):
                        raise
                    time.sleep(0.1)
        else:
            import fcntl

            fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def atomic_json(path, data):
    temporary = path.with_name(f"{uuid4().hex}.partial")
    try:
        write_json(temporary, data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def refresh(local, *, generation=None):
    local = Path(local).resolve()
    directory = local / "predictor"
    directory.mkdir(parents=True, exist_ok=True)
    failure = directory / "last-failure.json"
    with publish_lock(directory):
        snapshot = library_snapshot(local)
        catalog_bytes, catalog, _, _ = snapshot
        if generation is not None and catalog["generation"] != generation:
            return None
        try:
            result = refresh_snapshot(local, snapshot)
        except Exception as error:
            if (local / "catalog.json").read_bytes() == catalog_bytes:
                atomic_json(
                    failure,
                    dict(
                        generation=catalog["generation"],
                        at=datetime.now(UTC).isoformat(),
                        error=str(error),
                    ),
                )
            raise
        failure.unlink(missing_ok=True)
        return result


def refresh_snapshot(local, snapshot):
    catalog_bytes, catalog, _, report = snapshot
    entries = [r for r in catalog["races"] if r["status"] == "analysis_ready"]
    directory = local / "predictor"
    pointer = directory / "current.json"
    code = {
        p.relative_to(ROOT).as_posix(): digest(p)
        for p in sorted(
            [
                *Path(__file__).parent.glob("*.py"),
                Path(__file__).with_name("requirements.txt"),
                *(RESULTS / name for name in ("report.json", SEED_REPORT, SEED_MODEL)),
                *(ROOT / "sail_data").glob("*.py"),
            ]
        )
    }
    seed = initial_state()
    state = json.loads(pointer.read_bytes()) if pointer.exists() else seed
    needs_seed = state.get("seedModelId") != seed["seedModelId"]
    if needs_seed:
        state = {
            **state,
            **seed,
            "seenEvents": sorted(set(state["seenEvents"]).union(seed["seenEvents"])),
            "lastDate": max(state["lastDate"], seed["lastDate"]),
        }
    recipe = hashlib.sha256(json.dumps(code, sort_keys=True).encode()).hexdigest()
    if not entries:
        raise ValueError("La biblioteca necesita al menos una regata con análisis")
    sources = report["source_sha256"]
    sessions = {r["id"]: report["races"][r["id"]]["session_sha256"] for r in entries}
    if (
        not needs_seed
        and state.get("recipe") == recipe
        and state.get("sourceHashes") == sources
        and state.get("sessionHashes") == sessions
    ):
        run_directory = directory / "runs" / state["run"]
        try:
            if all(
                digest(run_directory / f"{race_id}.predictions.json")
                == artifact["sha256"]
                for race_id, artifact in state["races"].items()
            ):
                return state
        except OSError:
            # Regenerate the publication if an artifact is missing or unreadable.
            pass

    run_id = uuid4().hex
    output = directory / "runs" / run_id
    output.mkdir(parents=True)
    split = plan_update(entries, state)
    records, provenance = prepare(local, output, snapshot=snapshot, split=split)
    model_state, review = review_candidate(records, entries, split[1], state, output)
    races = write_predictions(
        output, records, provenance, model_state["model"], model_state["modelId"]
    )
    updated_at = datetime.now(UTC).isoformat()
    published = {
        **model_state,
        "generation": catalog["generation"],
        "recipe": recipe,
        "run": run_id,
        "races": races,
        "review": review["decision"],
        "sourceHashes": sources,
        "sessionHashes": sessions,
        "monitor": monitoring(
            entries, provenance, races, model_state, review, updated_at
        ),
    }
    write_json(
        output / "report.json",
        dict(
            **review,
            provenance=provenance,
            code_sha256=code,
            artifact_sha256={
                p.name: digest(p) for p in sorted(output.iterdir()) if p.is_file()
            },
            active_model_id=published["modelId"],
            published_at=updated_at,
            monitor=published["monitor"],
        ),
    )
    if (local / "catalog.json").read_bytes() != catalog_bytes or any(
        digest(ROOT / p) != expected for p, expected in code.items()
    ):
        raise ValueError("Cambió la biblioteca o el código durante el cálculo")
    atomic_json(pointer, published)
    return published


def refresh_after_publication(local, report):
    if not report["counts"].get("analysis_ready"):
        return
    try:
        result = refresh(local, generation=report["generation"])
        if result is not None:
            print_result(result)
    except Exception as error:
        print(
            f"PREDICTOR: falló la actualización: {error}", file=sys.stderr, flush=True
        )


def print_result(result):
    print(
        f"PREDICTOR {result['review']} · {len(result['races'])} regatas con estimaciones",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, default=ROOT / "frontend/.local")
    print_result(refresh(parser.parse_args().library))
