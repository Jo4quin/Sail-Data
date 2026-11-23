"""Extract neighboring frames and retained calibration for fixed wind review cases.

Read-only diagnostic: leg labels are model outputs, not independent wind truth.
The exported-frame resolution is preserved; no missing second is interpolated.
"""

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from audit_wind import digest, read_events, support


def utc(stamp):
    return datetime.fromtimestamp(stamp / 1000, timezone.utc).isoformat()


def calibration(wind):
    saved = (wind.get("state") or {}).get("calibration")
    if not saved:
        return None
    return {
        "timestamp_ms": saved["timestamp_ms"],
        "timestamp_utc": utc(saved["timestamp_ms"]),
        "from_deg": saved["wind_from_deg"],
        "tacks": saved["tacks"],
        "historical_not_fresh_support": wind["source"] != "estimated_tack_bisector",
    }


def frame(event):
    wind = event["wind"]
    assigned = [r for r in event["rows"] if r.get("leg_status") == "assigned"]
    return {
        "timestamp_ms": event["timestamp_ms"],
        "timestamp_utc": utc(event["timestamp_ms"]),
        **support(wind),
        "assigned_by_leg": dict(Counter(r["leg_index"] for r in assigned)),
        "classified_by_leg": dict(
            Counter(f"{r['leg_index']}:{r.get('leg_type')}" for r in assigned)
        ),
        "fresh_tack_sizes": [t["boats"] for t in wind.get("tacks", [])]
        if wind["source"] == "estimated_tack_bisector"
        else [],
        "candidate_legs": wind.get("candidate_legs", []),
    }


def inspect_cases(library, cases_path, output):
    library, cases_path, output = map(Path.resolve, (library, cases_path, output))
    definitions = json.loads(cases_path.read_bytes())
    catalog_path = library / "catalog.json"
    catalog = json.loads(catalog_path.read_bytes())
    report_path = library / "library" / catalog["generation"] / "report.json"
    report = json.loads(report_path.read_bytes())
    hashes = {
        catalog_path: definitions["catalogSha256"],
        report_path: definitions["generationReportSha256"],
    }
    for path, expected in hashes.items():
        if digest(path) != expected:
            raise ValueError("La biblioteca no corresponde a los casos seleccionados")
    dataset = Path(report["dataset"]).resolve()
    if output.exists() or any(
        p == output or p in output.parents for p in (library, dataset)
    ):
        raise ValueError("La salida debe ser nueva y externa a biblioteca y fuentes")
    grouped = defaultdict(list)
    for number, case in enumerate(definitions["reviewCases"], 1):
        grouped[case["raceId"]].append((number, case))
    result = {
        "schemaVersion": 1,
        "caseDefinitionSha256": digest(cases_path),
        "scriptSha256": digest(Path(__file__)),
        "generation": catalog["generation"],
        "independentWindReference": None,
        "cases": [],
    }
    for race_id, cases in grouped.items():
        detail = report["races"][race_id]
        evidence = Path(detail["evidence_file"])
        hashes[evidence] = detail["evidence_sha256"]
        if digest(evidence) != hashes[evidence]:
            raise ValueError(f"Evidencia alterada: {race_id}")
        session_file = library / "library" / catalog["generation"] / f"{race_id}.json"
        hashes[session_file] = detail["session_sha256"]
        if digest(session_file) != hashes[session_file]:
            raise ValueError(f"Sesión alterada: {race_id}")
        race = json.loads(session_file.read_bytes())["races"][0]
        start_ms = round(
            datetime.fromisoformat(
                race["raceStartUtc"].replace("Z", "+00:00")
            ).timestamp()
            * 1000
        )
        requested = {case["timestamp_ms"] for _, case in cases}
        selected, preceding, frames, last_assigned = {}, {}, [], None
        previous_calibration = None
        for event in read_events(evidence):
            point = frame(event)
            if frames and point["timestamp_ms"] <= frames[-1]["timestamp_ms"]:
                raise ValueError("La evidencia no avanza en el tiempo")
            frames.append(point)
            if point["assigned_by_leg"]:
                last_assigned = point["timestamp_utc"]
            if event["timestamp_ms"] in requested:
                selected[event["timestamp_ms"]] = event
                preceding[event["timestamp_ms"]] = previous_calibration
            previous_calibration = calibration(event["wind"])
        if requested != selected.keys():
            raise ValueError(f"Falta un instante de revisión: {race_id}")
        for number, case in cases:
            stamp = case["timestamp_ms"]
            index = next(i for i, p in enumerate(frames) if p["timestamp_ms"] == stamp)
            event = selected[stamp]
            if any(
                frames[index][key] != case[key]
                for key in ("source", "from_deg", "reference_leg_index")
            ):
                raise ValueError("El caso no coincide con la evidencia")
            # Expose the assigned intervals at the selected instant to audit
            # passages before/after the gun; do not infer maneuvers from one turn.
            assignments = [
                {
                    k: row.get(k)
                    for k in (
                        "competitor_id",
                        "leg_index",
                        "leg_type",
                        "leg_start_timestamp_ms",
                        "leg_end_timestamp_ms",
                        "leg_passing_source_records",
                        "gps_course_deg",
                        "gps_speed_knots",
                        "sync_position_status",
                        "sync_kinematics_uses_future_data",
                    )
                }
                for row in event["rows"]
                if row.get("leg_status") == "assigned"
            ]
            result["cases"].append(
                {
                    "number": number,
                    "raceId": race_id,
                    "name": race["name"],
                    "event": race["event"],
                    "raceStartUtc": race["raceStartUtc"],
                    "secondsAfterGun": (stamp - start_ms) / 1000,
                    "evidenceSha256": hashes[evidence],
                    "sessionSha256": hashes[session_file],
                    "samplingSeconds": detail["sampling_seconds"],
                    "selected": frames[index],
                    "before": frames[max(0, index - 3) : index],
                    "after": frames[index + 1 : index + 4],
                    "previousCalibration": preceding[stamp],
                    "selectedCalibration": calibration(event["wind"]),
                    "assignments": assignments,
                    "lastAssignedDisplayFrameUtc": last_assigned,
                }
            )
        print(f"Revisados {len(cases)} casos: {race_id}", flush=True)
    for path, expected in hashes.items():
        if digest(path) != expected:
            raise ValueError("Las fuentes cambiaron durante la revisión")
    result["cases"].sort(key=lambda case: case["number"])
    output.mkdir(parents=True)
    (output / "context.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    inspect_cases(args.library, args.cases, args.output)
