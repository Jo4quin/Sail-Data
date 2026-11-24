"""Publish lazy-loaded maneuver evidence without altering existing replay metrics."""

import argparse
import csv
import gzip
import hashlib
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
from export_silver import digest

from experiments.predictor.pipeline import refresh_after_publication
from sail_data.maneuvers import VERSION, build_maneuver_analysis
from sail_data.pipeline import _read_control_blocks, process_race


def prepare_library(local, only=None):
    local = Path(local).resolve()
    pointer = local / "catalog.json"
    original = pointer.read_bytes()
    catalog = json.loads(original)
    old = local / "library" / catalog["generation"]
    report = json.loads((old / "report.json").read_bytes())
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
    available = {e["id"] for e in catalog["races"] if e["status"] != "unavailable"}
    targets = available if only is None else set(only)
    if not targets <= available:
        raise ValueError("Regata ajena al catálogo disponible")
    complete = {}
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
                session_file = old / f"{race_id}.json"
                session_hash = digest(session_file)
                if session_hash != report["races"][race_id]["session_sha256"]:
                    raise ValueError("Sesión alterada fuera de la biblioteca")
                key = hashlib.sha256(
                    json.dumps([hashes, code, session_hash], sort_keys=True).encode()
                ).hexdigest()
                cache = local / "maneuver-cache" / key
                cache.mkdir(parents=True, exist_ok=True)
                data_file, detail_file = cache / "analysis.json", cache / "report.json"
                detail = (
                    json.loads(detail_file.read_bytes())
                    if detail_file.exists()
                    else None
                )
                if (
                    detail
                    and data_file.exists()
                    and digest(data_file) == detail["maneuver_sha256"]
                ):
                    for _ in block:
                        pass
                else:
                    while current and order[current[0]] < order[race_id]:
                        current = next(controls, None)
                    control_rows = (
                        current[1] if current and current[0] == race_id else []
                    )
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
                    race = json.loads(session_file.read_bytes())["races"][0]
                    analysis = build_maneuver_analysis(
                        prepared,
                        meta=meta,
                        boats=grouped["boats.csv"][race_id],
                        route=route,
                        passings=passes,
                        race=race,
                    )
                    del prepared
                    content = json.dumps(
                        analysis,
                        ensure_ascii=False,
                        allow_nan=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                    if len(content) > 64 * 1024 * 1024:
                        raise ValueError("El análisis de maniobras supera 64 MiB")
                    with atomic_output(data_file) as temporary:
                        temporary.write_bytes(content)
                    detail = dict(
                        maneuver_sha256=digest(data_file),
                        maneuver_version=VERSION,
                        maneuver_bytes=len(content),
                        maneuver_events=len(analysis["events"]),
                        maneuver_marks=len(analysis["marks"]),
                    )
                    with atomic_output(detail_file) as temporary:
                        temporary.write_text(json.dumps(detail), encoding="utf-8")
                complete[race_id] = (data_file, detail)
                print(
                    f"MANIOBRAS {len(complete)}/{len(targets)} · {races[race_id]['race_name']} · {detail['maneuver_events']} detecciones, {detail['maneuver_marks']} pasos",
                    flush=True,
                )
        for _ in controls:
            pass
    finally:
        controls.close()
    if set(complete) != targets:
        raise ValueError("Faltan regatas para completar la publicación")
    if hashes != {n: digest(dataset / n) for n in SOURCE_NAMES} or code != {
        str(p.relative_to(ROOT)): digest(p) for p in code_paths
    }:
        raise ValueError(
            "Cambió la fuente o código; resultados guardados, no publicados"
        )
    if pointer.read_bytes() != original:
        raise ValueError(
            "Cambió el catálogo; repetir para reutilizar resultados guardados"
        )
    generation = str(time.time_ns())
    directory = local / "library" / generation
    directory.mkdir()
    for race_id in available:
        os.link(old / f"{race_id}.json", directory / f"{race_id}.json")
        if race_id in complete:
            data_file, detail = complete[race_id]
            os.link(data_file, directory / f"{race_id}.maneuvers.json")
            report["races"][race_id].update(detail)
        elif (old / f"{race_id}.maneuvers.json").exists():
            os.link(
                old / f"{race_id}.maneuvers.json",
                directory / f"{race_id}.maneuvers.json",
            )
    report.update(generation=generation, maneuver_code_sha256=code)
    catalog["generation"] = generation
    (directory / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    content = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
    (directory / "catalog.json").write_text(content, encoding="utf-8")
    with atomic_output(pointer) as temporary:
        temporary.write_text(content, encoding="utf-8")
    print(f"PUBLICADOS {len(complete)} análisis de maniobras", flush=True)
    refresh_after_publication(local, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "frontend/.local")
    parser.add_argument("--race", action="append")
    args = parser.parse_args()
    prepare_library(args.output, args.race)
