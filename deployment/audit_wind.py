"""Summarize observable wind support from immutable backend evidence.

This audits the published display frames (5/10/15/30 s), not all 1 s snapshots.
Support is not an accuracy probability. No estimator or tactical score is changed.
"""

import argparse
import csv
import gzip
import json
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend/scripts"))
from export_silver import digest

MELILLA = "d336b280-786c-013f-5e61-04421a259aad"
REVIEWED_TYPES = ["upwind", "reach", "downwind", "upwind", "downwind", "reach"]


def distribution(values):
    ordered = sorted(values)
    return dict(
        count=len(ordered),
        median=median(ordered) if ordered else None,
        p95=ordered[math.ceil(len(ordered) * 0.95) - 1] if ordered else None,
        max=ordered[-1] if ordered else None,
    )


def support(wind):
    """Retained tack members never count as fresh support for a held value."""
    fresh = wind["source"] == "estimated_tack_bisector"
    tacks = wind.get("tacks", []) if fresh else []
    return dict(
        source=wind["source"],
        from_deg=wind["ins_wind_from_deg"],
        avg_from_deg=wind["avg_wind_from_deg"],
        age_s=wind["wind_age_s"],
        reference_leg_index=wind.get("reference_leg_index"),
        fresh_boats=wind["used_boats"] if fresh else 0,
        min_boats_per_tack=min(t["boats"] for t in tacks) if len(tacks) == 2 else None,
        max_tack_deviation_deg=max(t["max_deviation_deg"] for t in tacks)
        if len(tacks) == 2 and all(t["max_deviation_deg"] is not None for t in tacks)
        else None,
    )


def summarize(events, *, reviewed_types=None):
    sources, ages, supports, weak_tacks, deviations = Counter(), [], [], [], []
    changes, cases, violations = [], {}, Counter()
    previous, previous_time = None, None
    classified, wrong, unclassified = 0, 0, 0
    for event in events:
        stamp, wind = event["timestamp_ms"], event["wind"]
        if previous_time is not None and stamp <= previous_time:
            raise ValueError("La evidencia debe avanzar en el tiempo")
        assigned = [row for row in event["rows"] if row.get("leg_status") == "assigned"]
        point = dict(
            timestamp_ms=stamp,
            assigned_boats=len(assigned),
            observed_leg_types=sorted(
                {row.get("leg_type") or "unclassified" for row in assigned}
            ),
            **support(wind),
        )
        source = point["source"]
        sources[source] += 1
        direction = point["from_deg"]
        if direction is not None and not (
            math.isfinite(direction) and 0 <= direction < 360
        ):
            violations["invalid_direction"] += 1
        if source == "unavailable" and direction is not None:
            violations["unavailable_with_direction"] += 1
        if source != "estimated_tack_bisector" and wind["used_boats"] != 0:
            violations["retained_value_with_fresh_support"] += 1
        if point["age_s"] is not None:
            ages.append(point["age_s"])
        if source == "estimated_tack_bisector":
            supports.append(point["fresh_boats"])
            n = point["min_boats_per_tack"]
            if n is None or n < 1 or point["age_s"] != 0:
                violations["invalid_fresh_bisector_support"] += 1
            if n is not None:
                weak_tacks.append(n)
                if n < cases.get("smallest_tack", {}).get(
                    "min_boats_per_tack", math.inf
                ):
                    cases["smallest_tack"] = point
            if point["max_tack_deviation_deg"] is not None:
                deviations.append(point["max_tack_deviation_deg"])
        if source == "held_previous" and point["age_s"] is not None:
            if point["age_s"] > cases.get("oldest_held", {}).get("age_s", -1):
                cases["oldest_held"] = point
        cases.setdefault("first_" + source, point)
        if previous is not None and direction is not None:
            # Full direction, modulo 360. A missing value breaks the comparison.
            change = abs((direction - previous + 180) % 360 - 180)
            changes.append(change)
            if change > cases.get("largest_change", {}).get("change_deg", -1):
                cases["largest_change"] = dict(
                    **point, change_deg=change, gap_s=(stamp - previous_time) / 1000
                )
        previous, previous_time = direction, stamp
        if reviewed_types is not None:
            for row in event["rows"]:
                if row.get("leg_status") != "assigned":
                    continue
                index = row["leg_index"]
                if index not in reviewed_types:
                    raise ValueError("Pierna sin tipo revisado")
                kind = row.get("leg_type")
                if kind is None:
                    unclassified += 1
                else:
                    classified += 1
                    wrong += kind != reviewed_types[index]
    return dict(
        evidence_frames=sum(sources.values()),
        sources_in_display_frames=dict(sources),
        fresh_support_boats=distribution(supports),
        smaller_tack_boats=distribution(weak_tacks),
        fresh_frames_with_one_boat_on_smaller_tack=sum(n == 1 for n in weak_tacks),
        max_tack_deviation_deg=distribution(deviations),
        wind_age_s=distribution(ages),
        absolute_change_between_display_frames_deg=distribution(changes),
        invariant_violations=dict(violations),
        reviewed_leg_types=(
            dict(
                classified_rows=classified,
                incorrect_rows=wrong,
                unclassified_rows=unclassified,
            )
            if reviewed_types is not None
            else None
        ),
        review_cases=cases,
    )


def read_events(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def audit(local, output):
    local, output = Path(local).resolve(), Path(output).resolve()
    if output.exists() or output == local or local in output.parents:
        raise ValueError("Elegir una salida nueva fuera de la biblioteca")
    catalog_file = local / "catalog.json"
    catalog_hash = digest(catalog_file)
    catalog = json.loads(catalog_file.read_bytes())
    directory = local / "library" / catalog["generation"]
    report_file = directory / "report.json"
    report_hash = digest(report_file)
    report = json.loads(report_file.read_bytes())
    if report["generation"] != catalog["generation"]:
        raise ValueError("El reporte no pertenece a la generación del catálogo")
    dataset = Path(report["dataset"]).resolve()
    if output == dataset or dataset in output.parents:
        raise ValueError("La auditoría debe escribirse fuera del dataset")
    results, pending, reviews = {}, [], []
    for entry in catalog["races"]:
        race_id = entry["id"]
        if entry["status"] != "analysis_ready":
            pending.append(
                dict(
                    race_id=race_id, status=entry["status"], reason=entry.get("reason")
                )
            )
            continue
        detail = report["races"][race_id]
        evidence = Path(detail["evidence_file"])
        if digest(evidence) != detail["evidence_sha256"]:
            raise ValueError(f"Evidencia alterada: {race_id}")
        result = summarize(
            read_events(evidence),
            reviewed_types=dict(enumerate(REVIEWED_TYPES))
            if race_id == MELILLA
            else None,
        )
        if digest(evidence) != detail["evidence_sha256"]:
            raise ValueError(f"Evidencia modificada durante la lectura: {race_id}")
        result.update(
            name=entry["name"],
            event=entry["event"],
            evidence_sha256=detail["evidence_sha256"],
            sampling_seconds=detail["sampling_seconds"],
            sources_at_1s={
                k.removeprefix("wind:"): v
                for k, v in detail["counts"].items()
                if k.startswith("wind:")
            },
        )
        results[race_id] = result
        for reason, case in result["review_cases"].items():
            reviews.append(
                dict(
                    race_id=race_id,
                    event=entry["event"],
                    race_name=entry["name"],
                    reason=reason,
                    timestamp_utc=datetime.fromtimestamp(
                        case["timestamp_ms"] / 1000, timezone.utc
                    ).isoformat(),
                    **case,
                    independent_reference_from_deg="",
                    reference_source="",
                    review_notes="",
                )
            )
        # Names stay in UTF-8 files; progress also works through a CP1252 pipe.
        print(f"AUDITADA {len(results)}: {race_id}", flush=True)
    if catalog_hash != digest(catalog_file) or report_hash != digest(report_file):
        raise ValueError("La biblioteca cambió durante la auditoría")
    result = dict(
        schema_version=1,
        generation=catalog["generation"],
        audit_script_sha256=digest(Path(__file__)),
        catalog_sha256=catalog_hash,
        report_sha256=report_hash,
        source_sha256=report["source_sha256"],
        code_sha256=report["code_sha256"],
        counts=dict(analyzed_races=len(results), pending_races=len(pending)),
        direction_accuracy="not_evaluated_no_independent_reference",
        confidence_calibration="not_validated",
        limits=[
            "Support, dispersion and freshness describe evidence, not an accuracy probability",
            "Detailed distributions use display frames; only sources_at_1s counts every second",
            "Long holds can include reach, downwind and post-finish periods",
            "Melilla reviewed leg types test consistency on one known course, not wind direction",
            "Review cases are selected extremes, not an unbiased validation set",
            "Preparation is retrospective; interpolation can use later GPS samples",
        ],
        races=results,
        pending=pending,
    )
    output.mkdir(parents=True)
    (output / "wind-audit.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    if reviews:
        fields = list(dict.fromkeys(key for row in reviews for key in row))
        with (output / "review-cases.csv").open(
            "w", encoding="utf-8", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(reviews)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.library, args.output)
    if any(r["invariant_violations"] for r in result["races"].values()):
        raise SystemExit("Se encontraron inconsistencias; ver wind-audit.json")
