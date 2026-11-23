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
    for key in ("source_sha256", "session_sha256", "split"):
        if actual["provenance"][key] != expected["provenance"][key]:
            raise ValueError(f"No coincide la procedencia histórica: {key}")
    for key in ("partitions", "selected_by_validation"):
        if actual[key] != expected[key]:
            raise ValueError(f"No coincide el resultado histórico: {key}")
    for name in ("gps_model.json", "gps_wind_model.json"):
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
            elif model[key] != original[key]:
                raise ValueError(f"No coincide {name}: {key}")
    for name, partitions in expected["models"].items():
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
