"""Calculate fleet analysis for catalog races with explicitly declared upwind seeds."""

import argparse
import csv
import gzip
import hashlib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import contextmanager
from datetime import datetime
from itertools import groupby
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend_replay import build_replay
from connect_library import EXCLUDED_RACE, ROOT, SOURCE_NAMES, catalog_entry, table
from export_silver import MAX_SESSION_BYTES, digest, utc_string

from experiments.predictor.pipeline import refresh_after_publication
from sail_data.course_geometry import build_control_tracks, resolve_control_identities
from sail_data.leg_summary import build_leg_summary
from sail_data.pipeline import _read_control_blocks, process_race, synchronize_fleet


@contextmanager
def atomic_output(path):
    """Replace a cache entry without modifying any published hardlink to it."""
    with NamedTemporaryFile(
        dir=path.parent, prefix=".tmp-", suffix=".partial", delete=False
    ) as stream:
        temporary = Path(stream.name)
    try:
        yield temporary
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def cached_analysis(directory):
    """An interrupted or incomplete cache is a miss, never a completed result."""
    try:
        result = json.loads((directory / "report.json").read_text(encoding="utf-8"))
        if (
            digest(directory / "session.json") == result["session_sha256"]
            and digest(result["evidence_file"]) == result["evidence_sha256"]
        ):
            return result
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def reference_for(config, race_id):
    reference = config.get("races", {}).get(race_id, config.get("default"))
    if not isinstance(reference, dict):
        raise ValueError("Falta la confirmación de ceñida para esta regata")
    leg, note = reference.get("leg_index"), reference.get("confirmation")
    if type(leg) is not int or leg < 0 or not isinstance(note, str) or not note.strip():
        raise ValueError("La referencia debe identificar una pierna y su confirmación")
    return dict(
        leg_index=leg,
        confirmation=note.strip(),
        confirmed_at=config.get("confirmed_at"),
    )


def prepare_analysis(job):
    """One worker owns one race. Completed artifacts are reusable after interruption."""
    meta, boats, classes, route, passes, controls, raw, reference, directory, hashes = (
        job
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    prepared, excluded, preparation = process_race(
        raw, meta, route, passes, control_positions=controls
    )
    leg_summary = build_leg_summary(
        prepared, meta=meta, boats=boats, route=route, passings=passes
    )
    del raw
    if len({b["class_id"] for b in boats}) != 1:
        raise ValueError("La selección mezcla clases; requiere separar flotas")
    leg = reference["leg_index"]
    if not any(
        r["leg_status"] == "assigned"
        and r["leg_index"] == leg
        and r["geometry_status"] == "available"
        for r in prepared
    ):
        raise ValueError("Sin geometría y observaciones para la ceñida declarada")
    positions, _ = resolve_control_identities(controls, route)
    tracks = build_control_tracks(positions, meta["race_id"])
    start = round(
        datetime.fromisoformat(
            meta["race_start_utc"].replace("Z", "+00:00")
        ).timestamp()
        * 1000
    )
    synced, synchronization = synchronize_fleet(
        prepared,
        route,
        tracks,
        race_start_ms=start,
        control_references=preparation["control_references"],
    )
    del prepared
    # Bound browser payload while retaining 1 s wind updates and exact 30 s gains.
    max_frames = len(synced)
    display = next(
        (d for d in (5, 10, 15, 30) if max_frames / d * 850 < MAX_SESSION_BYTES * 0.90),
        30,
    )
    # Reports from older generations must keep their own immutable evidence too.
    evidence = directory / f"evidence-{uuid4().hex}.jsonl.gz"
    with (
        atomic_output(evidence) as temporary,
        gzip.open(temporary, "wt", encoding="utf-8", compresslevel=1) as stream,
    ):
        replay, start_ms, counts = build_replay(
            synced,
            boats=boats,
            route=route,
            comparison_group=f"{meta['race_id']}:{boats[0]['class_id']}",
            reference_upwind_leg=leg,
            display_seconds=display,
            evidence=lambda event: stream.write(
                json.dumps(event, allow_nan=False, separators=(",", ":")) + "\n"
            ),
        )
    del synced
    if not any(w["fromDeg"] is not None for w in replay["backendWind"]):
        raise ValueError("El backend no obtuvo una referencia de viento utilizable")
    selected_class = boats[0]["class_id"]
    class_name = next(
        (
            c.get("boat_class_name") or c.get("class_name")
            for c in classes
            if c["class_id"] == selected_class
        ),
        "Optimist",
    )
    replay["analysis"]["reference"] = reference
    race = dict(
        **replay,
        legSummary=leg_summary,
        id=meta["race_id"],
        eventId=meta["event_id"],
        name=meta["race_name"],
        event=meta["event_name"],
        date=meta["race_start_utc"][:10],
        location="Recorrido GPS",
        className=class_name,
        startUtc=utc_string(start_ms),
        raceStartUtc=meta["race_start_utc"],
        source=dict(
            kind="local",
            label="TracTrac · backend de Sail-Data",
            schema="backend-fleet-replay-1",
            processingMode="retrospective",
            fleetSize=len(boats),
            samplingSeconds=display,
            synchronizationSeconds=1,
            rankScope="leg",
            gainHorizonSeconds=30,
            bronzeTelemetrySha256=hashes["telemetry.csv.gz"],
        ),
    )
    content = json.dumps(
        dict(schemaVersion=1, races=[race]),
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(content) > MAX_SESSION_BYTES or counts["exported_points"] > 300000:
        raise ValueError("La sesión calculada supera el límite de visualización")
    with atomic_output(directory / "session.json") as temporary:
        temporary.write_bytes(content)
    report = dict(
        reference=reference,
        counts=counts,
        preparation=preparation,
        excluded_rows=len(excluded),
        synchronization=synchronization,
        input_rows=preparation["counts"]["input_rows"]
        if "counts" in preparation
        else None,
        points=counts["exported_points"],
        session_bytes=len(content),
        session_sha256=digest(directory / "session.json"),
        evidence_file=str(evidence),
        evidence_sha256=digest(evidence),
        sampling_seconds=display,
        entry=catalog_entry(meta, dict(races=[race]), "analysis_ready"),
    )
    report["entry"]["reference"] = reference
    # Write the completion marker last; reuse also checks both artifact hashes.
    with atomic_output(directory / "report.json") as temporary:
        temporary.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return report


def analyze_library(local, config_path, workers=2, only=None):
    local, config_path = Path(local).resolve(), Path(config_path).resolve()
    pointer = local / "catalog.json"
    original = pointer.read_bytes()
    catalog = json.loads(original)
    old_dir = local / "library" / catalog["generation"]
    report = json.loads((old_dir / "report.json").read_text(encoding="utf-8"))
    dataset = Path(report["dataset"])
    hashes = {n: digest(dataset / n) for n in SOURCE_NAMES}
    if hashes != report["source_sha256"]:
        raise ValueError("El dataset no coincide con la biblioteca conectada")
    config_bytes = config_path.read_bytes()
    config = json.loads(config_bytes)
    code_paths = sorted((ROOT / "sail_data").glob("*.py")) + [
        Path(__file__),
        Path(__file__).with_name("backend_replay.py"),
        Path(__file__).with_name("connect_library.py"),
        Path(__file__).with_name("export_silver.py"),
    ]
    code = {str(p.relative_to(ROOT)): digest(p) for p in code_paths}
    key = hashlib.sha256(
        json.dumps([hashes, code, config], sort_keys=True).encode("utf-8")
    ).hexdigest()
    cache = local / "analysis-cache" / key
    metadata = {n: table(dataset / n) for n in SOURCE_NAMES if n.endswith(".csv")}
    races = {r["race_id"]: r for r in metadata["races.csv"]}
    order = {id: i for i, id in enumerate(races)}
    entries = {e["id"]: e for e in catalog["races"]}
    targets = set(entries) if only is None else set(only)
    if not targets <= entries.keys() or EXCLUDED_RACE in targets:
        raise ValueError("Regata ajena al catálogo activo")
    references = {id: reference_for(config, id) for id in targets}
    grouped = {}
    for name in ("boats.csv", "classes.csv", "routes.csv", "control_passings.csv"):
        grouped[name] = defaultdict(list)
        for row in metadata[name]:
            grouped[name][row["race_id"]].append(row)
    completed, errors, pending = {}, {}, {}

    def accept(futures):
        for future in futures:
            id = pending.pop(future)
            try:
                completed[id] = future.result()
                print(
                    f"LISTA {len(completed)}/{len(targets)} · {races[id]['event_name']} · {races[id]['race_name']}",
                    flush=True,
                )
            except Exception as exc:
                errors[id] = str(exc)
                print(f"PENDIENTE {id}: {exc}", flush=True)

    with ProcessPoolExecutor(max_workers=workers) as pool:
        control_blocks = _read_control_blocks(
            dataset / "control_positions.csv.gz", order
        )
        try:
            current = next(control_blocks, None)
            with gzip.open(
                dataset / "telemetry.csv.gz", "rt", encoding="utf-8-sig", newline=""
            ) as stream:
                rows = (
                    {**r, "source_record": i}
                    for i, r in enumerate(csv.DictReader(stream), 2)
                )
                previous = -1
                for id, block in groupby(rows, key=lambda r: r["race_id"]):
                    if id not in order or order[id] <= previous:
                        raise ValueError("Telemetría desordenada")
                    previous = order[id]
                    if id not in targets:
                        for _ in block:
                            pass
                        continue
                    result = cached_analysis(cache / id)
                    if result is not None:
                        completed[id] = result
                        print(
                            f"REUTILIZADA {len(completed)}/{len(targets)} · {races[id]['race_name']}",
                            flush=True,
                        )
                        for _ in block:
                            pass
                        continue
                    while current and order[current[0]] < order[id]:
                        current = next(control_blocks, None)
                    controls = current[1] if current and current[0] == id else []
                    route = [
                        r
                        for r in grouped["routes.csv"][id]
                        if r["route_id"] == races[id]["route_id"]
                    ]
                    print(
                        f"CALCULANDO · {races[id]['event_name']} · {races[id]['race_name']}",
                        flush=True,
                    )
                    job = (
                        races[id],
                        grouped["boats.csv"][id],
                        grouped["classes.csv"][id],
                        route,
                        grouped["control_passings.csv"][id],
                        controls,
                        list(block),
                        references[id],
                        str(cache / id),
                        hashes,
                    )
                    pending[pool.submit(prepare_analysis, job)] = id
                    if len(pending) >= workers:
                        accept(wait(pending, return_when=FIRST_COMPLETED).done)
            while pending:
                accept(wait(pending, return_when=FIRST_COMPLETED).done)
        finally:
            control_blocks.close()
    for id in targets - completed.keys() - errors.keys():
        errors[id] = "Sin telemetría"
    if (
        hashes != {n: digest(dataset / n) for n in SOURCE_NAMES}
        or code != {str(p.relative_to(ROOT)): digest(p) for p in code_paths}
        or config_path.read_bytes() != config_bytes
    ):
        raise ValueError("Cambió la fuente, referencia o código; no se publica")
    if pointer.read_bytes() != original:
        raise ValueError(
            "La biblioteca cambió durante el cálculo; repetí para incorporar resultados guardados"
        )
    generation = str(time.time_ns())
    directory = local / "library" / generation
    directory.mkdir()
    for id, entry in entries.items():
        if id in completed:
            result = completed[id]
            entries[id] = result["entry"]
            report["races"][id] = {**report["races"].get(id, {}), **result}
            os.link(cache / id / "session.json", directory / f"{id}.json")
            # Recomputed wind/positions invalidate maneuver evidence for this race.
            for key in list(report["races"][id]):
                if key.startswith("maneuver_"):
                    del report["races"][id][key]
        elif entry["status"] != "unavailable":
            os.link(old_dir / f"{id}.json", directory / f"{id}.json")
            evidence = old_dir / f"{id}.maneuvers.json"
            if evidence.exists():
                if digest(evidence) != report["races"][id].get("maneuver_sha256"):
                    raise ValueError("El análisis de maniobras fue alterado")
                os.link(evidence, directory / evidence.name)
        if id in errors:
            entries[id]["reason"] = errors[id]
            report["races"].setdefault(id, {})["analysis_error"] = errors[id]
    counts = Counter(e["status"] for e in entries.values())
    counts["exported_points"] = sum(
        r.get("points", 0) for r in report["races"].values()
    )
    report.update(
        generation=generation,
        code_sha256=code,
        reference_config=config,
        reference_config_sha256=hashlib.sha256(config_bytes).hexdigest(),
        analysis_errors=errors,
        counts={**report["counts"], **dict(counts)},
    )
    for status in ("gps_ready", "analysis_ready", "unavailable"):
        report["counts"][status] = counts[status]
    catalog.update(generation=generation, races=list(entries.values()))
    (directory / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    content = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
    (directory / "catalog.json").write_text(content, encoding="utf-8")
    temporary = local / f"catalog.{generation}.partial"
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(pointer)
    print(f"ANÁLISIS PUBLICADO: {dict(counts)}; pendientes: {errors}", flush=True)
    refresh_after_publication(local, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "frontend/.local")
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    parser.add_argument("--race", action="append")
    args = parser.parse_args()
    analyze_library(args.output, args.references, args.workers, args.race)
