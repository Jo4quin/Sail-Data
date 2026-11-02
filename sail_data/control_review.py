"""Generate reviewable control-reference candidates from a completed silver run."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from sail_data.control_estimation import (
    estimate_control_references,
    sample_control_passages,
)


def run_control_review(source, silver, output, *, min_boats=5):
    """Reuse cleaned telemetry; check provenance and export estimates separately."""
    source, silver, output = (Path(p).resolve() for p in (source, silver, output))
    if any(output == p or p in output.parents for p in (source, silver)):
        raise ValueError("Review output must be outside bronze and silver")
    estimate_control_references([], min_boats=min_boats)
    silver_report_path = silver / "report.json"
    silver_report = json.loads(silver_report_path.read_text(encoding="utf-8"))
    hashes = {}
    for path in (
        source / "routes.csv",
        source / "control_passings.csv",
        silver / "telemetry.csv.gz",
        silver_report_path,
    ):
        with path.open("rb") as stream:
            hashes[path] = hashlib.file_digest(stream, "sha256").hexdigest()
    for name in ("routes.csv", "control_passings.csv"):
        if hashes[source / name] != silver_report["source_sha256"][name]:
            raise ValueError("Bronze metadata does not match this silver run")
    if (
        hashes[silver / "telemetry.csv.gz"]
        != silver_report["output_sha256"]["telemetry.csv.gz"]
    ):
        raise ValueError("Silver telemetry does not match its completed report")
    metadata = {}
    for name in ("routes.csv", "control_passings.csv"):
        grouped = defaultdict(list)
        with (source / name).open(encoding="utf-8-sig", newline="") as stream:
            for i, row in enumerate(csv.DictReader(stream), 2):
                grouped[row["race_id"]].append({**row, "source_record": i})
        metadata[name] = grouped
    output.mkdir(parents=True, exist_ok=False)
    report = dict(
        schema_version="control-review-1",
        mode="retrospective_candidates_only",
        parameters=dict(min_boats=min_boats, max_gap_ms=10000, turn_window_ms=15000),
        source_sha256={str(p): h for p, h in hashes.items()},
        code_sha256={
            name: hashlib.sha256(
                Path(__file__).with_name(name).read_bytes()
            ).hexdigest()
            for name in ("control_review.py", "control_estimation.py", "gps.py")
        },
        races=[],
        totals=Counter(),
    )
    seen = set()
    with gzip.open(
        silver / "telemetry.csv.gz", "rt", encoding="utf-8", newline=""
    ) as stream:
        for race, chunk in groupby(
            csv.DictReader(stream), key=lambda row: row["race_id"]
        ):
            if race in seen:
                raise ValueError("Noncontiguous silver race blocks")
            seen.add(race)
            rows = []
            for row in chunk:
                rows.append(
                    dict(
                        race_id=race,
                        competitor_id=row["competitor_id"],
                        timestamp_ms=int(row["timestamp_ms"]),
                        source_record=int(row["source_record"]),
                        latitude_clean=float(row["latitude_clean"])
                        if row["latitude_clean"]
                        else None,
                        longitude_clean=float(row["longitude_clean"])
                        if row["longitude_clean"]
                        else None,
                        route_id=row["route_id"],
                    )
                )
            route_ids = {r["route_id"] for r in rows}
            route = [
                r for r in metadata["routes.csv"][race] if r["route_id"] in route_ids
            ]
            samples = sample_control_passages(
                rows, route, metadata["control_passings.csv"][race]
            )
            estimates = estimate_control_references(samples, min_boats=min_boats)
            counts = Counter(sample["sample_status"] for sample in samples)
            report["totals"].update(counts)
            report["races"].append(
                dict(
                    race_id=race,
                    counts=dict(counts),
                    estimates=estimates,
                    samples=samples,
                )
            )
    for path, expected in hashes.items():
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Input changed during review: {path}")
    (output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("silver", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--min-boats", type=int, default=5)
    args = parser.parse_args()
    result = run_control_review(
        args.source, args.silver, args.output, min_boats=args.min_boats
    )
    print(json.dumps(result["totals"], sort_keys=True))
