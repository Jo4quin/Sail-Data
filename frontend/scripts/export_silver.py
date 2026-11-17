"""Adapt the existing silver CSV to the frontend contract without inventing metrics."""

import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

EARTH_RADIUS_M = 6371008.8
MAX_SESSION_BYTES = 32 * 1024 * 1024
SUPPORTED_SILVER_SCHEMAS = {
    "silver-partial-2-gps",
    "silver-partial-6-estimated-marks",
    "silver-partial-7-start-reference",
}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_csv(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def numeric(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def integer(value):
    number = numeric(value)
    return int(number) if number is not None and number.is_integer() else None


def coordinates(row):
    # A missing clean value is missing; do not silently restore an invalid original.
    lat = numeric(row.get("latitude_clean"))
    lon = numeric(row.get("longitude_clean"))
    if lat is None or lon is None or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        return None
    return lat, lon


def project(latitude, longitude, origin):
    """Local equirectangular projection for visualisation, not tactical metrics."""
    dlon = (longitude - origin[1] + 180) % 360 - 180
    x = EARTH_RADIUS_M * math.radians(dlon) * math.cos(math.radians(origin[0]))
    y = EARTH_RADIUS_M * math.radians(latitude - origin[0])
    return round(x, 3), round(y, 3)


def utc_string(timestamp_ms):
    return (
        datetime.fromtimestamp(timestamp_ms / 1000, timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )


def load_index(path, keys):
    result = {}
    for row in read_csv(path):
        key = tuple(row[k] for k in keys)
        if key in result:
            raise ValueError(f"Duplicate metadata key in {Path(path).name}: {key}")
        result[key] = row
    return result


def export_session(dataset, silver, output, sample_seconds=5, backend_commit=None):
    dataset, silver, output = (
        Path(dataset).resolve(),
        Path(silver).resolve(),
        Path(output).resolve(),
    )
    if (
        output == dataset
        or dataset in output.parents
        or output == silver
        or silver in output.parents
    ):
        raise ValueError("La salida debe estar fuera del dataset y de la silver")
    if not 1 <= sample_seconds <= 5:
        raise ValueError("sample_seconds debe estar entre 1 y 5")
    report = json.loads((silver / "report.json").read_text(encoding="utf-8-sig"))
    if report.get("schema_version") not in SUPPORTED_SILVER_SCHEMAS:
        raise ValueError(
            "Esquema silver no compatible; se requiere silver-partial-2-gps o "
            "silver-partial-6-estimated-marks o silver-partial-7-start-reference con report.json"
        )
    silver_hash = digest(silver / "telemetry.csv.gz")
    if report.get("output_sha256", {}).get("telemetry.csv.gz") != silver_hash:
        raise ValueError("La telemetría silver no coincide con el hash del informe")
    for name in ("races.csv", "manifest.json"):
        if digest(dataset / name) != report.get("source_sha256", {}).get(name):
            raise ValueError(f"{name} no corresponde a la fuente de esta silver")
    # These tables feed the frontend's provisional control geometry and analysis.
    # When the pipeline records them, reject a mix of different dataset versions.
    for name in ("routes.csv", "control_positions.csv.gz", "control_passings.csv"):
        expected = report.get("source_sha256", {}).get(name)
        if expected is not None and digest(dataset / name) != expected:
            raise ValueError(f"{name} no corresponde a la fuente de esta silver")
    races = load_index(dataset / "races.csv", ["race_id"])
    boats = load_index(dataset / "boats.csv", ["race_id", "competitor_id"])
    classes = load_index(dataset / "classes.csv", ["race_id", "class_id"])
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf-8-sig"))
    records, origins, counts = defaultdict(lambda: defaultdict(list)), {}, Counter()
    for silver_record, row in enumerate(read_csv(silver / "telemetry.csv.gz"), 2):
        counts["silver_rows_read"] += 1
        race_id, boat_id = row["race_id"], row["competitor_id"]
        if (race_id,) not in races or (race_id, boat_id) not in boats:
            raise ValueError("La telemetría refiere a una regata/barco sin metadatos")
        timestamp = integer(row.get("timestamp_ms"))
        if timestamp is None:
            raise ValueError("Timestamp inválido en silver")
        latlon = coordinates(row)
        if latlon and race_id not in origins:
            origins[race_id] = latlon
        records[race_id][boat_id].append((timestamp, silver_record, latlon, row))
    exported = []
    for race_id, fleet in records.items():
        meta = races[(race_id,)]
        if race_id not in origins:
            counts["races_without_coordinates"] += 1
            continue
        origin = origins[race_id]
        # Shared zero for every boat: first retained observation in this race.
        start_ms = min(item[0] for rows in fleet.values() for item in rows)
        output_boats = []
        for boat_id, rows in fleet.items():
            previous_timestamp, previous_bucket, previous_segment, previous_leg = (
                None,
                None,
                None,
                None,
            )
            broken = False
            points = []
            for timestamp, silver_record, latlon, row in sorted(
                rows, key=lambda item: item[0]
            ):
                if previous_timestamp is not None and timestamp == previous_timestamp:
                    raise ValueError("Clave regata/barco/tiempo duplicada en silver")
                gap = (
                    previous_timestamp is not None
                    and timestamp - previous_timestamp > 10000
                )
                previous_timestamp = timestamp
                if latlon is None:
                    counts["rows_without_usable_coordinates"] += 1
                    broken = True
                    continue
                elapsed = (timestamp - start_ms) / 1000
                if not 0 <= elapsed <= 86400:
                    raise ValueError("La sesión supera el límite de 24 horas del front")
                bucket = (timestamp - start_ms) // (sample_seconds * 1000)
                segment = integer(row.get("segment_id"))
                leg = (
                    integer(row.get("leg_index"))
                    if row.get("leg_status") == "assigned"
                    else None
                )
                if leg is not None and leg < 0:
                    leg = None
                discontinuity = (
                    broken or gap or (points and segment != previous_segment)
                )
                if (
                    bucket == previous_bucket
                    and not discontinuity
                    and leg == previous_leg
                ):
                    counts["rows_omitted_for_display_sampling"] += 1
                    continue
                speed = numeric(row.get("speed_kmh_clean"))
                speed = speed / 1.852 if speed is not None and speed >= 0 else None
                # Derived GPS bearing uses corrected coordinates. A missing bearing
                # remains absent instead of becoming a fabricated north heading.
                course = numeric(row.get("gps_course_deg"))
                course = course % 360 if course is not None else None
                x, y = project(*latlon, origin)
                points.append(
                    {
                        "t": elapsed,
                        "timestampMs": timestamp,
                        "x": x,
                        "y": y,
                        "speedKnots": round(speed, 6) if speed is not None else None,
                        "courseDeg": round(course, 6) if course is not None else None,
                        "leg": leg,
                        "quality": row.get("gps_position_quality") or "unknown",
                        "speedQuality": row.get("speed_quality") or "unknown",
                        "sourceRecord": integer(row.get("source_record")),
                        "silverRecord": silver_record,
                        "segmentId": segment,
                        "breakBefore": bool(discontinuity),
                    }
                )
                broken = False
                previous_bucket, previous_segment, previous_leg = bucket, segment, leg
            if not points:
                counts["boats_without_usable_coordinates"] += 1
                continue
            boat_meta = boats[(race_id, boat_id)]
            class_meta = classes.get((race_id, boat_meta.get("class_id")), {})
            label = (
                class_meta.get("boat_class_name")
                or class_meta.get("class_name")
                or "Clase sin identificar"
            )
            output_boats.append(
                {
                    "id": boat_id,
                    "name": (boat_meta.get("competitor_entry") or boat_id).strip(),
                    "sail": (boat_meta.get("boat_short_name") or "").strip(),
                    "className": label,
                    "points": points,
                }
            )
            counts["exported_points"] += len(points)
        if not output_boats:
            continue
        # Start with a well-covered real participant rather than one with a late tracker.
        output_boats.sort(key=lambda b: (-len(b["points"]), b["id"]))
        class_names = sorted(set(b["className"] for b in output_boats))
        exported.append(
            {
                "id": race_id,
                "name": meta["race_name"],
                "event": meta["event_name"],
                "date": (meta.get("race_start_utc") or utc_string(start_ms))[:10],
                "location": "Recorrido GPS",
                "className": " / ".join(class_names),
                "startUtc": utc_string(start_ms),
                "raceStartUtc": meta.get("race_start_utc"),
                "origin": {"latitude": origin[0], "longitude": origin[1]},
                "source": {
                    "kind": "local",
                    "label": "TracTrac · telemetría real procesada",
                    "processingMode": report.get("processing_mode", "retrospective"),
                    "schema": report["schema_version"],
                    "backendCommit": backend_commit,
                    "datasetGeneratedAt": manifest.get("generated_at"),
                    "silverSha256": silver_hash,
                    "bronzeTelemetrySha256": report["source_sha256"][
                        "telemetry.csv.gz"
                    ],
                    "samplingSeconds": sample_seconds,
                    "datasetRaceCount": len(races),
                },
                "marks": [],
                "wind": None,
                "boats": output_boats,
            }
        )
    if not exported:
        raise ValueError("No hay posiciones válidas para mostrar")
    if counts["exported_points"] > 300000:
        raise ValueError("Hay más de 300.000 posiciones; procesá menos regatas")
    session = {"schemaVersion": 1, "races": exported}
    from analytics import enrich

    analysis = enrich(session, dataset, read_csv, project)
    analytics_hash = digest(Path(__file__).with_name("analytics.py"))
    for race in exported:
        race["source"]["analyticsCodeSha256"] = analytics_hash
    content = json.dumps(
        session, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode("utf-8")
    if len(content) > MAX_SESSION_BYTES:
        raise ValueError("El archivo supera 32 MiB; procesá menos regatas")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".partial")
    temporary.write_bytes(content)
    temporary.replace(output)
    result = {
        "races": len(exported),
        "boats": sum(len(r["boats"]) for r in exported),
        "counts": dict(counts),
        "session_sha256": digest(output),
        "bytes": len(content),
        "silver_sha256": silver_hash,
        "metadata_sha256": {
            name: digest(dataset / name)
            for name in ("races.csv", "boats.csv", "classes.csv", "manifest.json")
        },
        "analysis": analysis,
        "analytics_code_sha256": analytics_hash,
        "sampling": "First existing observation in each bucket; preserve segment and leg boundaries. No interpolation.",
        "unavailable": [
            "validated_wind_direction",
            "wind_speed",
            "confirmed_manoeuvres",
            "predictions",
        ]
        if analysis["status"] == "descriptive"
        else ["gains", "wind", "manoeuvres", "predictions", "mark_geometry"],
    }
    if analysis["status"] == "descriptive":
        result["metadata_sha256"].update(
            {
                name: digest(dataset / name)
                for name in ("routes.csv", "control_positions.csv.gz")
            }
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--silver", required=True, type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / ".local/session.json",
    )
    parser.add_argument("--sample-seconds", type=int, default=5)
    args = parser.parse_args()
    print(
        json.dumps(
            export_session(args.dataset, args.silver, args.output, args.sample_seconds),
            indent=2,
        )
    )
