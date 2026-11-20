"""Build a lightweight championship catalog and independent prepared GPS sessions."""

import argparse
import csv
import gzip
import json
import re
import sys
import time
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from export_silver import MAX_SESSION_BYTES, coordinates, digest, project, utc_string

from sail_data.leg_summary import build_leg_summary
from sail_data.pipeline import _read_control_blocks, process_race

ROOT = Path(__file__).resolve().parents[2]
EXCLUDED_RACE = "6e95ad60-5033-013e-50a7-04421a259aad"
MELILLA = "d336b280-786c-013f-5e61-04421a259aad"
SOURCE_NAMES = (
    "races.csv",
    "boats.csv",
    "classes.csv",
    "routes.csv",
    "control_passings.csv",
    "control_positions.csv.gz",
    "telemetry.csv.gz",
    "manifest.json",
)


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [
            {**r, "source_record": n} for n, r in enumerate(csv.DictReader(stream), 2)
        ]


def gps_session(
    records,
    meta,
    boats,
    classes,
    source_hashes,
    active_count,
    *,
    route=None,
    passings=None,
):
    """Display existing prepared observations; no inferred wind, ranks or gains."""
    valid = [r for r in records if coordinates(r) is not None]
    if not valid:
        raise ValueError("Sin posiciones GPS utilizables después de preparar los datos")
    start_ms = min(r["timestamp_ms"] for r in records)
    origin = coordinates(
        min(valid, key=lambda r: (r["timestamp_ms"], r["competitor_id"]))
    )
    groups = defaultdict(list)
    for row in records:
        groups[row["competitor_id"]].append(row)
    metadata = {b["competitor_id"]: b for b in boats}
    output = []
    for boat_id, rows in sorted(groups.items()):
        if boat_id not in metadata:
            raise ValueError("Barco sin metadatos")
        points, previous_bucket, previous_leg, previous_segment = [], None, None, None
        broken = False
        for row in sorted(rows, key=lambda r: r["timestamp_ms"]):
            coords = coordinates(row)
            if coords is None:
                broken = True
                continue
            elapsed = (row["timestamp_ms"] - start_ms) / 1000
            if not 0 <= elapsed <= 86400:
                raise ValueError("Registro fuera del límite de 24 horas")
            leg = row["leg_index"] if row["leg_status"] == "assigned" else None
            segment = row["segment_id"]
            bucket = (row["timestamp_ms"] - start_ms) // 5000
            changed = leg != previous_leg or segment != previous_segment
            if bucket == previous_bucket and not changed and not broken:
                continue
            x, y = project(*coords, origin)
            speed = row.get("gps_speed_knots")
            points.append(
                dict(
                    t=elapsed,
                    timestampMs=row["timestamp_ms"],
                    x=x,
                    y=y,
                    speedKnots=speed,
                    courseDeg=row.get("gps_course_deg"),
                    leg=leg,
                    quality=row["gps_position_quality"],
                    speedQuality="derived_gps",
                    sourceRecord=row["source_record"],
                    segmentId=segment,
                    breakBefore=bool(
                        points and (broken or changed or elapsed - points[-1]["t"] > 10)
                    ),
                )
            )
            previous_bucket, previous_leg, previous_segment = bucket, leg, segment
            broken = False
        if points:
            boat = metadata[boat_id]
            output.append(
                dict(
                    id=boat_id,
                    name=(boat.get("competitor_entry") or boat_id).strip(),
                    sail=(boat.get("boat_short_name") or "").strip(),
                    points=points,
                )
            )
    if not output:
        raise ValueError("Sin barcos con posiciones visualizables")
    output.sort(key=lambda b: (-len(b["points"]), b["id"]))
    class_names = sorted(
        {c.get("boat_class_name") or c.get("class_name") or "Optimist" for c in classes}
    )
    return dict(
        schemaVersion=1,
        races=[
            dict(
                id=meta["race_id"],
                eventId=meta["event_id"],
                name=meta["race_name"],
                event=meta["event_name"],
                date=meta["race_start_utc"][:10],
                location="Recorrido GPS",
                className=" / ".join(class_names),
                startUtc=utc_string(start_ms),
                raceStartUtc=meta["race_start_utc"],
                origin=dict(latitude=origin[0], longitude=origin[1]),
                boats=output,
                legSummary=build_leg_summary(
                    records, meta=meta, boats=boats, route=route, passings=passings
                )
                if route is not None and passings is not None
                else None,
                marks=[],
                controls=[],
                wind=None,
                source=dict(
                    kind="local",
                    label="TracTrac · GPS preparado por Sail-Data",
                    processingMode="retrospective",
                    schema="gps-library-1",
                    datasetRaceCount=active_count,
                    samplingSeconds=5,
                    fleetSize=len(boats),
                    bronzeTelemetrySha256=source_hashes["telemetry.csv.gz"],
                ),
                analysis=dict(
                    version="gps-prepared-v1",
                    description="GPS limpio y piernas por pasos confirmados. Puestos, ganancias y viento pendientes de una referencia de ceñida.",
                ),
            )
        ],
    )


def catalog_entry(meta, session, status, reason=None):
    race = session["races"][0] if session else None
    points = race["boats"][0]["points"] if race else []
    stride = max(1, (len(points) + 59) // 60)
    return dict(
        id=meta["race_id"],
        eventId=meta["event_id"],
        event=meta["event_name"],
        name=meta["race_name"],
        date=meta["race_start_utc"][:10],
        className=race["className"] if race else "Optimist",
        status=status,
        reason=reason,
        boatCount=len(race["boats"]) if race else 0,
        duration=max(b["points"][-1]["t"] for b in race["boats"]) if race else None,
        preview=[dict(x=p["x"], y=p["y"]) for p in points[::stride]],
    )


def build_library(dataset, local):
    dataset, local = Path(dataset).resolve(), Path(local).resolve()
    if local == dataset or dataset in local.parents:
        raise ValueError("La biblioteca debe estar fuera del dataset")
    hashes = {name: digest(dataset / name) for name in SOURCE_NAMES}
    code_paths = sorted((ROOT / "sail_data").glob("*.py")) + [
        Path(__file__),
        Path(__file__).with_name("export_silver.py"),
    ]
    code_hashes = {str(p.relative_to(ROOT)): digest(p) for p in code_paths}
    metadata = {
        name: table(dataset / name) for name in SOURCE_NAMES if name.endswith(".csv")
    }
    races = {r["race_id"]: r for r in metadata["races.csv"]}
    if len(races) != len(metadata["races.csv"]):
        raise ValueError("Identificador de regata duplicado")
    if any(not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", key) for key in races):
        raise ValueError("Identificador de regata no compatible")
    active = {key: value for key, value in races.items() if key != EXCLUDED_RACE}
    order = {key: i for i, key in enumerate(races)}
    grouped = {}
    for name in ("boats.csv", "classes.csv", "routes.csv", "control_passings.csv"):
        grouped[name] = defaultdict(list)
        for row in metadata[name]:
            grouped[name][row["race_id"]].append(row)
    reusable = None
    connection_path, session_path = local / "connection.json", local / "session.json"
    if connection_path.exists() and session_path.exists():
        connection = json.loads(connection_path.read_text(encoding="utf-8"))
        if (
            connection.get("mode") == "backend-fleet-replay-1"
            and connection.get("source_sha256") == hashes
            and connection.get("session_sha256") == digest(session_path)
        ):
            candidate = json.loads(session_path.read_text(encoding="utf-8"))
            if (
                len(candidate.get("races", [])) == 1
                and candidate["races"][0]["id"] == MELILLA
                and candidate["races"][0].get("analysis", {}).get("version")
                == "backend-fleet-30s-v1"
            ):
                reusable = candidate
    generation = str(time.time_ns())
    directory = local / "library" / generation
    directory.mkdir(parents=True, exist_ok=False)
    entries, evidence, seen, totals = [], {}, set(), Counter()
    control_blocks = _read_control_blocks(dataset / "control_positions.csv.gz", order)
    try:
        current = next(control_blocks, None)
        with gzip.open(
            dataset / "telemetry.csv.gz", "rt", encoding="utf-8-sig", newline=""
        ) as stream:
            records = (
                {**r, "source_record": n}
                for n, r in enumerate(csv.DictReader(stream), 2)
            )
            previous_rank = -1
            for race_id, block in groupby(records, key=lambda r: r["race_id"]):
                if race_id not in races or order[race_id] <= previous_rank:
                    raise ValueError("Bloques de telemetría fuera de orden o repetidos")
                previous_rank = order[race_id]
                seen.add(race_id)
                while current and order[current[0]] < order[race_id]:
                    current = next(control_blocks, None)
                controls = current[1] if current and current[0] == race_id else []
                if race_id == EXCLUDED_RACE:
                    totals["excluded_race_rows"] += sum(1 for _ in block)
                    continue
                meta = active[race_id]
                raw = list(block)
                totals["active_source_rows"] += len(raw)
                print(
                    f"{len(entries) + 1}/{len(active)} · {meta['event_name']} · {meta['race_name']}",
                    flush=True,
                )
                session, status, reason = None, "unavailable", None
                detail = dict(input_rows=len(raw))
                try:
                    if race_id == MELILLA and reusable:
                        session, status = reusable, "analysis_ready"
                        detail["reused_analysis_sha256"] = digest(session_path)
                    else:
                        prepared, rejected, preparation = process_race(
                            raw,
                            meta,
                            [
                                r
                                for r in grouped["routes.csv"][race_id]
                                if r["route_id"] == meta["route_id"]
                            ],
                            grouped["control_passings.csv"][race_id],
                            control_positions=controls,
                        )
                        detail.update(
                            preparation=preparation, excluded_rows=len(rejected)
                        )
                        session = gps_session(
                            prepared,
                            meta,
                            grouped["boats.csv"][race_id],
                            grouped["classes.csv"][race_id],
                            hashes,
                            len(active),
                            route=[
                                r
                                for r in grouped["routes.csv"][race_id]
                                if r["route_id"] == meta["route_id"]
                            ],
                            passings=grouped["control_passings.csv"][race_id],
                        )
                        status = "gps_ready"
                    content = json.dumps(
                        session,
                        ensure_ascii=False,
                        allow_nan=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                    point_count = sum(
                        len(b["points"]) for b in session["races"][0]["boats"]
                    )
                    if len(content) > MAX_SESSION_BYTES or point_count > 300000:
                        raise ValueError(
                            "La regata supera los límites de la sesión; requiere otro muestreo"
                        )
                    target = directory / f"{race_id}.json"
                    target.write_bytes(content)
                    detail.update(
                        session_sha256=digest(target),
                        session_bytes=len(content),
                        points=point_count,
                    )
                    totals["exported_points"] += point_count
                except ValueError as error:
                    session, status, reason = None, "unavailable", str(error)
                    detail["error"] = reason
                entries.append(catalog_entry(meta, session, status, reason))
                evidence[race_id] = detail
                totals[status] += 1
                del raw
        # Exhaust controls as well, so invalid trailing blocks do not go unchecked.
        for _ in control_blocks:
            pass
    finally:
        control_blocks.close()
    for race_id in active.keys() - seen:
        entries.append(
            catalog_entry(
                active[race_id], None, "unavailable", "Sin telemetría en la fuente"
            )
        )
        totals["unavailable"] += 1
    if hashes != {name: digest(dataset / name) for name in SOURCE_NAMES}:
        raise ValueError("La fuente cambió durante la preparación")
    if code_hashes != {str(p.relative_to(ROOT)): digest(p) for p in code_paths}:
        raise ValueError("El código cambió durante la preparación")
    entries.sort(key=lambda r: (r["date"], r["eventId"], r["id"]), reverse=True)
    ready = [e for e in entries if e["status"] != "unavailable"]
    catalog = dict(
        schemaVersion=1,
        generation=generation,
        races=entries,
        sourceRaceCount=len(races),
        activeRaceCount=len(active),
        eventCount=len({r["event_id"] for r in active.values()}),
        defaultRaceId=next(
            (e["id"] for e in ready if e["status"] == "analysis_ready"),
            ready[0]["id"] if ready else None,
        ),
        exclusions=[
            dict(
                id=EXCLUDED_RACE,
                reason="Exclusión acordada por inconsistencias de recorrido y pasos",
            )
        ],
    )
    report = dict(
        dataset=str(dataset),
        source_sha256=hashes,
        code_sha256=code_hashes,
        generation=generation,
        counts=dict(totals),
        races=evidence,
        selection="exclude_uuid_preserve_original_source_records",
    )
    (directory / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    content = json.dumps(catalog, ensure_ascii=False, separators=(",", ":"))
    (directory / "catalog.json").write_text(content, encoding="utf-8")
    partial = local / "catalog.json.partial"
    partial.write_text(content, encoding="utf-8")
    partial.replace(local / "catalog.json")
    print(
        f"Biblioteca lista: {len(entries)} regatas, {catalog['eventCount']} campeonatos. {dict(totals)}",
        flush=True,
    )
    return catalog, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "frontend/.local")
    args = parser.parse_args()
    try:
        build_library(args.dataset, args.output)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"No se pudo preparar la biblioteca: {exc}\n")
