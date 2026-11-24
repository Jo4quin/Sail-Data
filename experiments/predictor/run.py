"""Offline first-upwind predictor: raw past GPS -> existing future 30 s gain label."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import platform
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.predictor.boosting import (
    BOOSTING_KIND,
    BOOSTING_NAME,
    fit_boosting,
    predict_boosting,
)
from experiments.predictor.features import (
    BASE_FEATURES,
    HORIZON_MS,
    STEP_MS,
    WIND_FEATURES,
    feature_frames,
    first_axis,
)
from sail_data.pipeline import _read_control_blocks

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def utc_ms(value):
    return round(
        datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000
    )


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [
            {**r, "source_record": i} for i, r in enumerate(csv.DictReader(stream), 2)
        ]


def write_json(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def split_events(entries):
    """Chronological 60/20/20 championship split, fixed before viewing labels."""
    events = defaultdict(list)
    for e in entries:
        events[e["eventId"]].append(e)
    if len(events) < 5:
        raise ValueError("At least five championships are required for this pilot")
    ordered = sorted(events, key=lambda k: (max(e["date"] for e in events[k]), k))
    train_end, validation_end = int(len(ordered) * 0.6), int(len(ordered) * 0.8)
    groups = {
        "train": ordered[:train_end],
        "validation": ordered[train_end:validation_end],
        "test": ordered[validation_end:],
    }
    assignment = {
        e["id"]: partition
        for partition, ids in groups.items()
        for id in ids
        for e in events[id]
    }
    dates = {
        partition: [e["date"] for id in ids for e in events[id]]
        for partition, ids in groups.items()
    }
    if max(dates["train"]) > min(dates["validation"]) or max(dates["validation"]) > min(
        dates["test"]
    ):
        raise ValueError("Championships overlap the chronological boundaries")
    return assignment, groups


def targets_from_session(session):
    """Use first-leg labels whose initial reference was upwind."""
    labels = {}
    for b in session["boats"]:
        upwind_starts = {
            p["timestampMs"]
            for p in b["points"]
            if p.get("leg") == 0 and p.get("legType") == "upwind"
        }
        for p in b["points"]:
            if p.get("leg") != 0 or p.get("gainStatus") != "computed":
                continue
            a, z = p["gainStartMs"], p["gainEndMs"]
            if z - a != HORIZON_MS or z != p["timestampMs"]:
                raise ValueError("Unexpected label horizon or display alignment")
            if a not in upwind_starts:
                continue
            key = (b["id"], a)
            if key in labels:
                raise ValueError("Duplicate label")
            labels[key] = dict(
                target_gain_m=p["gainM"], label_end_ms=z, label_peers=p["gainPeers"]
            )
    return labels


def library_snapshot(local):
    catalog_bytes = (local / "catalog.json").read_bytes()
    catalog = json.loads(catalog_bytes)
    generation = local / "library" / catalog["generation"]
    report = json.loads((generation / "report.json").read_bytes())
    return catalog_bytes, catalog, generation, report


def prepare(local, output, *, snapshot=None, split=None):
    if snapshot is None:
        snapshot = library_snapshot(local)
    catalog_bytes, catalog, generation, report = snapshot
    dataset = Path(report["dataset"])
    hashes = {n: digest(dataset / n) for n in report["source_sha256"]}
    if hashes != report["source_sha256"]:
        raise ValueError("Source hashes do not match the published library")
    entries = [r for r in catalog["races"] if r["status"] == "analysis_ready"]
    assignment, groups = split_events(entries) if split is None else split
    write_json(
        output / "split.json", dict(races=assignment, events=groups, entries=entries)
    )
    metadata = {
        name: read_table(dataset / (name + ".csv"))
        for name in ("races", "boats", "routes", "control_passings")
    }
    races = {r["race_id"]: r for r in metadata["races"]}
    order = {id: i for i, id in enumerate(races)}
    grouped = {}
    for name in ("boats", "routes", "control_passings"):
        grouped[name] = defaultdict(list)
        for r in metadata[name]:
            grouped[name][r["race_id"]].append(r)
    control_blocks = _read_control_blocks(dataset / "control_positions.csv.gz", order)
    current = next(control_blocks, None)
    race_reports, session_hashes = {}, {}
    records, wind_counts = [], Counter()
    try:
        with gzip.open(
            dataset / "telemetry.csv.gz", "rt", encoding="utf-8-sig", newline=""
        ) as stream:
            raw = (
                {**r, "source_record": i}
                for i, r in enumerate(csv.DictReader(stream), 2)
            )
            previous = -1
            for id, block in groupby(raw, key=lambda r: r["race_id"]):
                if id not in order or order[id] <= previous:
                    raise ValueError("Unexpected telemetry race order")
                previous = order[id]
                if id not in assignment:
                    for _ in block:
                        pass
                    continue
                while current and order[current[0]] < order[id]:
                    current = next(control_blocks, None)
                controls = current[1] if current and current[0] == id else []
                meta = races[id]
                route = [
                    r
                    for r in grouped["routes"][id]
                    if r["route_id"] == meta["route_id"]
                ]
                boats = {r["competitor_id"] for r in grouped["boats"][id]}
                if len({r["class_id"] for r in grouped["boats"][id]}) != 1:
                    raise ValueError("Mixed-class race")
                start_ms = utc_ms(meta["race_start_utc"])
                path = generation / f"{id}.json"
                content = path.read_bytes()
                session_hashes[id] = hashlib.sha256(content).hexdigest()
                if session_hashes[id] != report["races"][id]["session_sha256"]:
                    raise ValueError("Session hash mismatch")
                session = json.loads(content)["races"][0]
                del content
                if session["id"] != id or session["source"]["gainHorizonSeconds"] != 30:
                    raise ValueError("Unexpected session")
                # The initial axis and features of the trained model cover leg 0.
                is_first_upwind = session["analysis"]["reference"]["leg_index"] == 0
                labels = targets_from_session(session) if is_first_upwind else {}
                diagnostic = dict(
                    partition=assignment[id],
                    event_id=meta["event_id"],
                    event=meta["event_name"],
                    race=meta["race_name"],
                    available_labels=len(labels),
                )
                race_reports[id] = diagnostic
                # Count only labeled windows on the predictor's grid for coverage.
                anchor = utc_ms(session["startUtc"])
                diagnostic["scheduled_labels"] = sum(
                    t >= start_ms and (t - anchor) % STEP_MS == 0 for _, t in labels
                )
                if not diagnostic["scheduled_labels"]:
                    diagnostic.update(
                        status="excluded", reason="no_scheduled_labels", examples=0
                    )
                    for _ in block:
                        pass
                    continue
                try:
                    axis = first_axis(controls, route, id, start_ms)
                except ValueError as exc:
                    diagnostic.update(status="excluded", reason=str(exc), examples=0)
                    for _ in block:
                        pass
                    print(f"SKIP {id}: {exc}", flush=True)
                    continue
                # This grid is fixed from the replay's time origin, not chosen from successful targets.
                frames = feature_frames(
                    list(block),
                    grouped["control_passings"][id],
                    boats=boats,
                    race_id=id,
                    route_id=meta["route_id"],
                    axis=axis,
                    start_ms=start_ms,
                    end_ms=utc_ms(meta["tracking_end_utc"]),
                    anchor_ms=anchor,
                )
                counts = Counter()
                for f in frames:
                    counts["eligible_feature_rows"] += 1
                    if f["feature_available_at_ms"] > f["decision_ms"]:
                        raise AssertionError("Future feature detected")
                    label = labels.get((f["boat_id"], f["decision_ms"]))
                    if label is None:
                        counts["missing_target"] += 1
                        continue
                    f.update(
                        **label, partition=assignment[id], event_id=meta["event_id"]
                    )
                    records.append(f)
                    counts["examples"] += 1
                    wind_counts[f["wind_source"]] += 1
                diagnostic.update(status="prepared", **dict(counts), axis=axis)
                print(
                    f"DATA {assignment[id]} {meta['race_name']}: {counts['examples']} examples",
                    flush=True,
                )
    finally:
        control_blocks.close()
    if (local / "catalog.json").read_bytes() != catalog_bytes or hashes != {
        n: digest(dataset / n) for n in hashes
    }:
        raise ValueError("Inputs changed during preparation")
    # Compact, auditable examples; IDs and provenance are never model inputs.
    with (
        (output / "examples.jsonl.gz").open("wb") as file,
        gzip.GzipFile(filename="", fileobj=file, mode="wb", mtime=0) as compressed,
        io.TextIOWrapper(compressed, encoding="utf-8", newline="\n") as stream,
    ):
        for record in records:
            stream.write(
                json.dumps(
                    record, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                )
                + "\n"
            )
    return records, dict(
        source_sha256=hashes,
        catalog_sha256=hashlib.sha256(catalog_bytes).hexdigest(),
        generation=catalog["generation"],
        label_producer_code_sha256=report["code_sha256"],
        session_sha256=session_hashes,
        races=race_reports,
        wind_sources=dict(wind_counts),
        split=groups,
        active_races=len(catalog["races"]),
        analyzed_races=len(entries),
    )


def evaluate(rows, predictions):
    import numpy as np

    by_race = defaultdict(list)
    for row, prediction in zip(rows, predictions):
        by_race[row["race_id"]].append(abs(row["target_gain_m"] - float(prediction)))
    per_race = {id: float(np.mean(errors)) for id, errors in sorted(by_race.items())}
    return dict(
        examples=len(rows),
        races=len(per_race),
        mae_m=float(np.mean([e for v in by_race.values() for e in v])),
        macro_race_mae_m=float(np.mean(list(per_race.values()))),
        std_race_mae_m=float(np.std(list(per_race.values()))),
        per_race_mae_m=per_race,
    )


def fit_damped_vmg_scale(rows, extrapolations, targets):
    """Minimize macro-race MAE over scale factors in [0, 1]."""
    import numpy as np

    nonzero = extrapolations != 0
    if not nonzero.any():
        return 0.0
    counts = Counter(r["race_id"] for r in rows)
    race_sizes = np.array([counts[r["race_id"]] for r in rows])
    ratios = targets[nonzero] / extrapolations[nonzero]
    # Each absolute residual is |target / VMG - scale| times |VMG|.
    weights = np.abs(extrapolations[nonzero]) / race_sizes[nonzero]
    order = np.argsort(ratios)
    cumulative = np.cumsum(weights[order])
    center = np.searchsorted(cumulative, cumulative[-1] / 2)
    return float(np.clip(ratios[order[center]], 0.0, 1.0))


def bootstrap_improvement(race_event, candidate_errors, baseline_errors):
    import numpy as np

    errors_by_event = defaultdict(list)
    for id, error in candidate_errors.items():
        errors_by_event[race_event[id]].append(baseline_errors[id] - error)
    events = sorted(errors_by_event)
    rng = np.random.default_rng(1729)
    improvements = [
        np.mean(
            [
                d
                for e in rng.choice(events, len(events), replace=True)
                for d in errors_by_event[e]
            ]
        )
        for _ in range(2000)
    ]
    return dict(
        unit="meters of macro-race MAE reduction; positive is better",
        resampling_unit="championship",
        seed=1729,
        repetitions=2000,
        events=len(events),
        percentile_95=np.percentile(improvements, [2.5, 97.5]).tolist(),
    )


def train(records, output):
    import numpy as np
    import scipy
    import sklearn
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    parts = {
        p: [r for r in records if r["partition"] == p]
        for p in ("train", "validation", "test")
    }
    if any(len({r["race_id"] for r in rows}) < 2 for rows in parts.values()):
        raise ValueError("Too few usable races in one partition")
    y = {p: np.array([r["target_gain_m"] for r in rows]) for p, rows in parts.items()}
    models, validation = {}, {}
    for name, features in (
        ("gps", BASE_FEATURES),
        ("gps_wind", BASE_FEATURES + WIND_FEATURES),
    ):
        X = {
            p: np.array([[r["features"][k] for k in features] for r in rows])
            for p, rows in parts.items()
        }
        candidates = []
        for alpha in (1.0, 10.0, 100.0):
            model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
            model.fit(X["train"], y["train"])
            metrics = evaluate(parts["validation"], model.predict(X["validation"]))
            candidates.append((metrics["macro_race_mae_m"], alpha, model, metrics))
        _, alpha, model, _ = min(candidates, key=lambda r: (r[0], r[1]))
        validation[name] = [{"alpha": a, **m} for _, a, _, m in candidates]
        scaler, ridge = model.steps[0][1], model.steps[1][1]
        artifact = dict(
            features=features,
            mean=scaler.mean_.tolist(),
            scale=scaler.scale_.tolist(),
            coefficients=ridge.coef_.tolist(),
            intercept=float(ridge.intercept_),
            alpha=alpha,
            horizon_seconds=30,
            scope="first_upwind_only",
            training_partition="train",
        )
        write_json(output / (name + "_model.json"), artifact)
        models[name] = {p: model.predict(X[p]) for p in parts}
        if name == "gps_wind":
            boosting, artifact = fit_boosting(X["train"], y["train"], features)
            write_json(output / (BOOSTING_NAME + "_model.json"), artifact)
            models[BOOSTING_NAME] = {p: boosting.predict(X[p]) for p in parts}
    models["zero"] = {p: np.zeros(len(rows)) for p, rows in parts.items()}
    models["train_median"] = {
        p: np.full(len(rows), np.median(y["train"])) for p, rows in parts.items()
    }
    models["train_mean"] = {
        p: np.full(len(rows), np.mean(y["train"])) for p, rows in parts.items()
    }
    extrapolations = {
        p: (HORIZON_MS / 1000)
        * np.array([r["features"]["relative_fleet_vmg_mps"] for r in rows])
        for p, rows in parts.items()
    }
    models["constant_relative_vmg"] = extrapolations
    vmg_scale = fit_damped_vmg_scale(
        parts["train"], extrapolations["train"], y["train"]
    )
    models["damped_relative_vmg"] = {
        p: vmg_scale * forecasts for p, forecasts in extrapolations.items()
    }
    scores = {
        name: {p: evaluate(parts[p], predictions[p]) for p in parts}
        for name, predictions in models.items()
    }
    selected = min(
        ("gps", "gps_wind", BOOSTING_NAME),
        key=lambda name: scores[name]["validation"]["macro_race_mae_m"],
    )
    # Descriptive uncertainty, resampling whole championships rather than rows.
    race_event = {r["race_id"]: r["event_id"] for r in parts["test"]}
    selected_errors = scores[selected]["test"]["per_race_mae_m"]
    with (output / "test_predictions.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        fields = [
            "race_id",
            "boat_id",
            "decision_ms",
            "label_end_ms",
            "target_gain_m",
            *models,
        ]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for i, row in enumerate(parts["test"]):
            writer.writerow(
                {
                    **{k: row[k] for k in fields[:5]},
                    **{
                        name: float(predictions["test"][i])
                        for name, predictions in models.items()
                    },
                }
            )
    return dict(
        models=scores,
        selected_by_validation=selected,
        baseline_parameters=dict(
            damped_relative_vmg=dict(
                scale=vmg_scale,
                training_partition="train",
                fit_metric="macro_race_mae_m",
            )
        ),
        test_improvement_vs_zero_bootstrap=bootstrap_improvement(
            race_event, selected_errors, scores["zero"]["test"]["per_race_mae_m"]
        ),
        test_improvement_vs_damped_vmg_bootstrap=bootstrap_improvement(
            race_event,
            selected_errors,
            scores["damped_relative_vmg"]["test"]["per_race_mae_m"],
        ),
        validation_candidates=validation,
        partitions={
            p: dict(
                examples=len(rows),
                races=len({r["race_id"] for r in rows}),
                events=len({r["event_id"] for r in rows}),
            )
            for p, rows in parts.items()
        },
        versions=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            scipy=scipy.__version__,
            sklearn=sklearn.__version__,
        ),
    )


def predict_saved(model, features):
    if model.get("kind") == BOOSTING_KIND:
        return predict_boosting(model, features)
    return model["intercept"] + sum(
        (features[k] - mu) / scale * c
        for k, mu, scale, c in zip(
            model["features"], model["mean"], model["scale"], model["coefficients"]
        )
    )


def run(local, output):
    output.mkdir(parents=True, exist_ok=False)
    paths = [*Path(__file__).parent.glob("*.py"), *(ROOT / "sail_data").glob("*.py")]
    code = {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)}
    records, provenance = prepare(local, output)
    result = train(records, output)
    result.update(
        provenance=provenance,
        code_sha256=code,
        artifact_sha256={
            p.name: digest(p) for p in sorted(output.iterdir()) if p.is_file()
        },
        commit=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        limitations=[
            "Retrospective backend-derived target, not an independently measured outcome.",
            "First upwind only; valid targets and reported initial controls select a subset.",
            "Reruns on the original test championships are exploratory because those championships were already evaluated.",
            "Wind recomputed from past raw GPS on a 30 s grid with existing domain rules; differs from replay inputs.",
            "Source timestamps are treated as availability times; reception latency is unknown.",
            "Offline pilot; no deployment, causal tactical recommendation or measured wind validation.",
        ],
    )
    if code != {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)}:
        raise ValueError("Code changed during execution")
    write_json(output / "report.json", result)
    print(
        json.dumps(
            {
                name: data["test"]["macro_race_mae_m"]
                for name, data in result["models"].items()
            },
            indent=2,
        ),
        flush=True,
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.library.resolve(), args.output.resolve())
