"""Add full-resolution leg summaries to a new generation of the current library."""

import argparse
import csv
import gzip
import json
import os
import sys
import time
from collections import defaultdict
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from analyze_library import atomic_output
from connect_library import ROOT, SOURCE_NAMES, table
from export_silver import MAX_SESSION_BYTES, digest

from experiments.predictor.pipeline import refresh_after_publication
from sail_data.leg_summary import build_leg_summary
from sail_data.pipeline import _read_control_blocks, process_race


def summarize_library(local):
    local = Path(local).resolve()
    pointer = local / "catalog.json"
    original = pointer.read_bytes()
    catalog = json.loads(original)
    old = local / "library" / catalog["generation"]
    report = json.loads((old / "report.json").read_text(encoding="utf-8"))
    dataset = Path(report["dataset"])
    hashes = {n: digest(dataset / n) for n in SOURCE_NAMES}
    if hashes != report["source_sha256"]:
        raise ValueError("El dataset no coincide con la biblioteca")
    code_paths = sorted((ROOT / "sail_data").glob("*.py")) + [Path(__file__)]
    code = {str(p.relative_to(ROOT)): digest(p) for p in code_paths}
    metadata = {n: table(dataset / n) for n in SOURCE_NAMES if n.endswith(".csv")}
    races = {r["race_id"]: r for r in metadata["races.csv"]}
    order = {key: i for i, key in enumerate(races)}
    grouped = {}
    for name in ("boats.csv", "routes.csv", "control_passings.csv"):
        grouped[name] = defaultdict(list)
        for row in metadata[name]:
            grouped[name][row["race_id"]].append(row)
    targets = {e["id"] for e in catalog["races"] if e["status"] != "unavailable"}
    generation = str(time.time_ns())
    directory = local / "library" / generation
    directory.mkdir()
    seen = set()
    controls = _read_control_blocks(dataset / "control_positions.csv.gz", order)
    try:
        current = next(controls, None)
        with gzip.open(
            dataset / "telemetry.csv.gz", "rt", encoding="utf-8-sig", newline=""
        ) as stream:
            rows = (
                {**r, "source_record": n}
                for n, r in enumerate(csv.DictReader(stream), 2)
            )
            previous = -1
            for race_id, block in groupby(rows, key=lambda r: r["race_id"]):
                if race_id not in order or order[race_id] <= previous:
                    raise ValueError("Telemetría desordenada")
                previous = order[race_id]
                if race_id not in targets:
                    for _ in block:
                        pass
                    continue
                while current and order[current[0]] < order[race_id]:
                    current = next(controls, None)
                control_rows = current[1] if current and current[0] == race_id else []
                meta = races[race_id]
                route = [
                    r
                    for r in grouped["routes.csv"][race_id]
                    if r["route_id"] == meta["route_id"]
                ]
                passes = grouped["control_passings.csv"][race_id]
                prepared, _, _ = process_race(
                    list(block), meta, route, passes, control_positions=control_rows
                )
                summary = build_leg_summary(
                    prepared,
                    meta=meta,
                    boats=grouped["boats.csv"][race_id],
                    route=route,
                    passings=passes,
                )
                del prepared
                session = json.loads(
                    (old / f"{race_id}.json").read_text(encoding="utf-8")
                )
                session["races"][0]["legSummary"] = summary
                content = json.dumps(
                    session, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                ).encode("utf-8")
                if len(content) > MAX_SESSION_BYTES:
                    raise ValueError(f"La sesión supera 32 MiB: {race_id}")
                target = directory / f"{race_id}.json"
                target.write_bytes(content)
                report["races"][race_id].update(
                    session_sha256=digest(target),
                    session_bytes=len(content),
                    leg_summary_version=summary["version"],
                )
                seen.add(race_id)
                evidence = old / f"{race_id}.maneuvers.json"
                if evidence.exists():
                    if digest(evidence) != report["races"][race_id].get(
                        "maneuver_sha256"
                    ):
                        raise ValueError("El análisis de maniobras fue alterado")
                    os.link(evidence, directory / evidence.name)
                print(
                    f"RESUMEN {len(seen)}/{len(targets)} · {meta['event_name']} · {meta['race_name']}",
                    flush=True,
                )
        for _ in controls:
            pass
    finally:
        controls.close()
    if seen != targets:
        raise ValueError("Falta telemetría para completar los resúmenes")
    if hashes != {n: digest(dataset / n) for n in SOURCE_NAMES} or code != {
        str(p.relative_to(ROOT)): digest(p) for p in code_paths
    }:
        raise ValueError("Cambió la fuente o código durante el cálculo")
    if pointer.read_bytes() != original:
        raise ValueError("Cambió la biblioteca durante el cálculo")
    report.update(generation=generation, leg_summary_code_sha256=code)
    catalog["generation"] = generation
    (directory / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    content = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
    (directory / "catalog.json").write_text(content, encoding="utf-8")
    with atomic_output(pointer) as temporary:
        temporary.write_text(content, encoding="utf-8")
    print(f"PUBLICADOS {len(seen)} resúmenes; generación {generation}", flush=True)
    refresh_after_publication(local, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "frontend/.local")
    summarize_library(parser.parse_args().output)
