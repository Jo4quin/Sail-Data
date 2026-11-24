"""Check a reproduction against the archived 30 s experiment."""

import argparse
import json
from pathlib import Path

from numpy.testing import assert_allclose


def read_json(directory, name):
    return json.loads((directory / name).read_bytes())


def verify(output, reference):
    expected = read_json(reference, "report.json")
    actual = read_json(output, "report.json")
    expected_selection = expected["selected_by_validation"]
    actual_selection = actual["selected_by_validation"]
    expected_models = expected["models"]
    boosting_report = reference / "gradient_boosting_report.json"
    if boosting_report.exists():
        published = read_json(reference, boosting_report.name)
        expected_selection = published["selected_by_validation"]
        expected_models = {**expected_models, **published["models"]}
    elif "gradient_boosting" not in expected_models:
        # Older references selected from the two Ridge variants only.
        actual_selection = min(
            ("gps", "gps_wind"),
            key=lambda name: actual["models"][name]["validation"]["macro_race_mae_m"],
        )
    for key in ("source_sha256", "session_sha256", "split"):
        if actual["provenance"][key] != expected["provenance"][key]:
            raise ValueError(f"No coincide la procedencia histórica: {key}")
    if (
        actual["partitions"] != expected["partitions"]
        or actual_selection != expected_selection
    ):
        raise ValueError("No coinciden las particiones o la selección histórica")
    for method in ("gps", "gps_wind", "gradient_boosting"):
        if method not in expected_models:
            continue
        name = f"{method}_model.json"
        model, original = read_json(output, name), read_json(reference, name)
        for key in original:
            if key in {"mean", "scale", "coefficients", "intercept"}:
                assert_allclose(
                    model[key],
                    original[key],
                    atol=1e-9,
                    rtol=0,
                    err_msg=f"{name}: {key}",
                )
            elif key == "trees":
                for tree, archived in zip(model[key], original[key], strict=True):
                    for node, sample in zip(tree, archived, strict=True):
                        if isinstance(node, list) and isinstance(sample, list):
                            if node[:1] != sample[:1] or node[2:] != sample[2:]:
                                raise ValueError(f"No coincide la estructura de {name}")
                            node, sample = node[1], sample[1]
                        elif isinstance(node, list) or isinstance(sample, list):
                            raise ValueError(f"No coincide la estructura de {name}")
                        assert_allclose(node, sample, atol=1e-9, rtol=0, err_msg=name)
            elif model[key] != original[key]:
                raise ValueError(f"No coincide {name}: {key}")
    for name, partitions in expected_models.items():
        for partition, metrics in partitions.items():
            measured = actual["models"][name][partition]
            if measured["per_race_mae_m"].keys() != metrics["per_race_mae_m"].keys():
                raise ValueError(f"No coinciden las regatas de {name}/{partition}")
            races = sorted(metrics["per_race_mae_m"])
            assert_allclose(
                [measured["per_race_mae_m"][r] for r in races],
                [metrics["per_race_mae_m"][r] for r in races],
                atol=1e-9,
                rtol=0,
                err_msg=f"{name}/{partition}: MAE por regata",
            )
            for metric in ("mae_m", "macro_race_mae_m", "std_race_mae_m"):
                assert_allclose(
                    measured[metric],
                    metrics[metric],
                    atol=1e-9,
                    rtol=0,
                    err_msg=f"{name}/{partition}: {metric}",
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    verify(args.output, Path(__file__).parent)
    print("Reproducción verificada contra la corrida histórica.")
