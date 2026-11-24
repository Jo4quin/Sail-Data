"""Training isolation and portable model inference, with optional ML dependencies."""

import csv
import json
from copy import deepcopy

import numpy as np
import pytest

from experiments.predictor.features import BASE_FEATURES, WIND_FEATURES
from experiments.predictor.run import fit_damped_vmg_scale, predict_saved, train


def records():
    return [
        dict(
            partition=p,
            race_id=f"{p}-{i % 3}",
            event_id=f"{p}-{i % 3}",
            boat_id="a",
            decision_ms=i * 30000,
            label_end_ms=(i + 1) * 30000,
            target_gain_m=2 * (i % 7) - 3,
            features={
                k: (i % 7) + j * 0.1
                for j, k in enumerate(BASE_FEATURES + WIND_FEATURES)
            },
        )
        for p in ("train", "validation", "test")
        for i in range(250)
    ]


def test_test_labels_do_not_change_training_selection_or_scalers(tmp_path):
    rows = records()
    first, second = tmp_path / "a", tmp_path / "b"
    first.mkdir()
    second.mkdir()
    a = train(rows, first)
    altered = deepcopy(rows)
    for r in altered:
        if r["partition"] == "test":
            r["target_gain_m"] += 10000
    b = train(altered, second)
    assert a["selected_by_validation"] == b["selected_by_validation"]
    assert a["baseline_parameters"] == b["baseline_parameters"]
    for name in ("gps", "gps_wind", "gradient_boosting"):
        assert (first / f"{name}_model.json").read_bytes() == (
            second / f"{name}_model.json"
        ).read_bytes()
        model = json.loads((first / f"{name}_model.json").read_bytes())
        if name == "gradient_boosting":
            assert any(len(tree) > 1 for tree in model["trees"])
        with (first / "test_predictions.csv").open(
            encoding="utf-8", newline=""
        ) as stream:
            predictions = list(csv.DictReader(stream))
        for r, saved in zip([r for r in rows if r["partition"] == "test"], predictions):
            assert predict_saved(model, r["features"]) == pytest.approx(
                float(saved[name])
            )


def test_vmg_damping_gives_each_training_race_equal_weight():
    rows = [dict(race_id=name) for name in ("a", "b", "c", "c", "c", "c", "c")]
    extrapolations = np.array([4, -4, 4, -4, 4, -4, 4])
    targets = np.array([1, -1, 3, -3, 3, -3, 3])
    assert fit_damped_vmg_scale(rows, extrapolations, targets) == pytest.approx(0.25)
    assert fit_damped_vmg_scale(rows, np.zeros(len(rows)), targets) == 0.0
