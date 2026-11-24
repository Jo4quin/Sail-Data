"""Connect the reviewed Melilla pilot to the current backend and local replay."""

import argparse
import csv
import gzip
import hashlib
import json
import platform
import subprocess
import sys
import time
from datetime import datetime
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend_replay import build_replay
from export_silver import MAX_SESSION_BYTES, digest, utc_string

from sail_data.course_geometry import build_control_tracks, resolve_control_identities
from sail_data.leg_summary import build_leg_summary
from sail_data.pipeline import process_race, synchronize_fleet

ROOT = Path(__file__).resolve().parents[2]

RACE_ID = "d336b280-786c-013f-5e61-04421a259aad"
ROUTE_ID = "d32f0740-786c-013f-5e59-04421a259aad"
CLASS_ID = "ad23ec30-786c-013f-5b18-04421a259aad"


def read_race(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        rows = (
            {**r, "source_record": n} for n, r in enumerate(csv.DictReader(stream), 2)
        )
        for race, block in groupby(rows, key=lambda r: r["race_id"]):
            if race == RACE_ID:
                return list(block)
    raise ValueError(f"Falta Melilla Race 6 en {path.name}")


def connect(dataset, local):
    dataset, local = Path(dataset).resolve(), Path(local).resolve()
    if local == dataset or dataset in local.parents:
        raise ValueError("La salida debe estar fuera del dataset")
    names = [
        "races.csv",
        "boats.csv",
        "classes.csv",
        "routes.csv",
        "control_passings.csv",
        "control_positions.csv.gz",
        "telemetry.csv.gz",
        "manifest.json",
    ]
    hashes = {name: digest(dataset / name) for name in names}
    tables = {
        name: read_race(dataset / name) for name in names if name != "manifest.json"
    }
    if len(tables["races.csv"]) != 1 or tables["races.csv"][0]["route_id"] != ROUTE_ID:
        raise ValueError("La regata no coincide con el caso revisado")
    meta = tables["races.csv"][0]
    boats = [b for b in tables["boats.csv"] if b["class_id"] == CLASS_ID]
    if len(boats) != 68 or len({b["competitor_id"] for b in boats}) != 68:
        raise ValueError("Se esperan los 68 Optimist de Melilla")
    fleet_ids = {b["competitor_id"] for b in boats}
    route = [r for r in tables["routes.csv"] if r["route_id"] == ROUTE_ID]
    if sorted(int(r["sequence"]) for r in route) != list(range(7)):
        raise ValueError("Se esperan los siete controles de Melilla")
    print("1/3 Preparando Melilla con la referencia de largada corregida", flush=True)
    prepared, excluded, preparation = process_race(
        [r for r in tables.pop("telemetry.csv.gz") if r["competitor_id"] in fleet_ids],
        meta,
        route,
        tables["control_passings.csv"],
        control_positions=tables["control_positions.csv.gz"],
    )
    controls, _ = resolve_control_identities(tables["control_positions.csv.gz"], route)
    tracks = build_control_tracks(controls, RACE_ID)
    race_start_ms = round(
        datetime.fromisoformat(
            meta["race_start_utc"].replace("Z", "+00:00")
        ).timestamp()
        * 1000
    )
    print("2/3 Sincronizando la flota a un segundo", flush=True)
    synchronized, synchronization = synchronize_fleet(
        prepared,
        route,
        tracks,
        race_start_ms=race_start_ms,
        control_references=preparation["control_references"],
    )
    code_paths = sorted((ROOT / "sail_data").glob("*.py")) + [
        Path(__file__),
        Path(__file__).with_name("backend_replay.py"),
        Path(__file__).with_name("export_silver.py"),
    ]
    code_hashes = {str(p.relative_to(ROOT)): digest(p) for p in code_paths}
    commit = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    local.mkdir(parents=True, exist_ok=True)
    run = local / "backend-runs" / str(time.time_ns())
    run.mkdir(parents=True)
    print("3/3 Calculando puestos, viento y ganancias de 30 s", flush=True)
    evidence_path = run / "evidence.jsonl.gz"
    with gzip.open(evidence_path, "wt", encoding="utf-8") as stream:
        replay, start_ms, counts = build_replay(
            synchronized,
            boats=boats,
            route=route,
            comparison_group="melilla-race6-optimist",
            reference_upwind_leg=0,
            evidence=lambda event: stream.write(
                json.dumps(event, allow_nan=False) + "\n"
            ),
        )
    manifest = json.loads((dataset / "manifest.json").read_text("utf-8-sig"))
    with (dataset / "races.csv").open(encoding="utf-8-sig") as f:
        dataset_count = sum(1 for _ in csv.DictReader(f))
    race = dict(
        **replay,
        legSummary=build_leg_summary(
            prepared,
            meta=meta,
            boats=boats,
            route=route,
            passings=[
                p
                for p in tables["control_passings.csv"]
                if p["competitor_id"] in fleet_ids
            ],
        ),
        id=RACE_ID,
        name=meta["race_name"],
        event=meta["event_name"],
        date=meta["race_start_utc"][:10],
        location="Melilla",
        className="Optimist",
        startUtc=utc_string(start_ms),
        raceStartUtc=meta["race_start_utc"],
        source=dict(
            kind="local",
            label="TracTrac · backend de Sail-Data",
            schema="backend-fleet-replay-1",
            processingMode="retrospective",
            backendCommit=commit,
            codeSha256=code_hashes,
            datasetGeneratedAt=manifest.get("generated_at"),
            datasetRaceCount=dataset_count,
            bronzeTelemetrySha256=hashes["telemetry.csv.gz"],
            fleetSize=len(boats),
            samplingSeconds=5,
            synchronizationSeconds=1,
            rankScope="leg",
            gainHorizonSeconds=30,
        ),
    )
    content = json.dumps(
        dict(schemaVersion=1, races=[race]),
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(content) > MAX_SESSION_BYTES or counts["exported_points"] > 300000:
        raise ValueError("La sesión excede los límites de visualización")
    if hashes != {name: digest(dataset / name) for name in names}:
        raise ValueError("La fuente cambió durante el procesamiento")
    if code_hashes != {str(p.relative_to(ROOT)): digest(p) for p in code_paths}:
        raise ValueError(
            "El código cambió durante el procesamiento; repetí la conexión"
        )
    report = dict(
        mode="backend-fleet-replay-1",
        dataset=str(dataset),
        backend_commit=commit,
        code_sha256=code_hashes,
        source_sha256=hashes,
        source_manifest=manifest,
        python=platform.python_version(),
        races=1,
        boats=len(replay["boats"]),
        counts=counts,
        preparation=preparation,
        excluded_rows=len(excluded),
        synchronization=synchronization,
        session_sha256=hashlib.sha256(content).hexdigest(),
        bytes=len(content),
        evidence_file=str(evidence_path),
        evidence_sha256=digest(evidence_path),
        parameters=dict(
            reference_upwind_leg=0,
            gain_horizon_seconds=30,
            display_seconds=5,
            neighbor_fraction=0.2,
            min_neighbors=8,
        ),
    )
    (run / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    # Keep each completed session; only switch the served file after all checks.
    (run / "session.json").write_bytes(content)
    temporary = local / "session.json.partial"
    temporary.write_bytes(content)
    temporary.replace(local / "session.json")
    (local / "connection.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Melilla conectada: {len(replay['boats'])} barcos; {counts['exported_points']} puntos. Evidencia: {run}"
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "frontend/.local")
    args = parser.parse_args()
    try:
        connect(args.dataset, args.output)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"No se pudo conectar Melilla: {exc}\n")
