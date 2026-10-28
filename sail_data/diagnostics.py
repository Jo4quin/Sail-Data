"""Read-only first-pass telemetry diagnostics; no physical rejection thresholds."""

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
from collections import Counter
from datetime import UTC, datetime
from itertools import groupby, islice
from pathlib import Path

NUMERIC_FIELDS = (
    "latitude",
    "longitude",
    "speed_kmh",
    "course_over_ground_deg",
    "height_m",
    "m_raw",
    "position_type",
)
REQUIRED_COLUMNS = (
    "event_id",
    "race_id",
    "competitor_id",
    "timestamp_utc",
    "timestamp_unix_ms",
    *NUMERIC_FIELDS,
)


def inspect_row(row):
    """Return parsed measurements and descriptive issues without changing input."""
    values, issues = {}, []
    for field in REQUIRED_COLUMNS:
        if not row[field].strip():
            issues.append(f"missing:{field}")
    for field in NUMERIC_FIELDS:
        raw = row[field]
        if not raw.strip():
            continue
        try:
            value = float(raw)
            if not math.isfinite(value):
                raise ValueError
            if field == "position_type" and not re.fullmatch(r"[+-]?[0-9]+", raw):
                raise ValueError
            values[field] = value
        except ValueError:
            issues.append(f"invalid_number:{field}")
    timestamp = row["timestamp_unix_ms"]
    if timestamp.strip():
        if re.fullmatch(r"[+-]?[0-9]+", timestamp):
            values["timestamp_unix_ms"] = int(timestamp)
        else:
            issues.append("invalid_integer:timestamp_unix_ms")
    if row["timestamp_utc"].strip():
        try:
            utc = datetime.fromisoformat(row["timestamp_utc"].replace("Z", "+00:00"))
            if utc.utcoffset() is None:
                raise ValueError
            delta = utc - datetime(1970, 1, 1, tzinfo=UTC)
            utc_us = (delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds
            if "timestamp_unix_ms" in values:
                if utc_us != values["timestamp_unix_ms"] * 1000:
                    issues.append("timestamp_representations_disagree")
        except (ValueError, OverflowError):
            issues.append("invalid_datetime:timestamp_utc")
    for field, bound in (("latitude", 90), ("longitude", 180)):
        if field in values and not -bound <= values[field] <= bound:
            issues.append(f"out_of_range:{field}")
    if values.get("speed_kmh", 0) < 0:
        issues.append("negative_speed")
    return values, issues


def profile_race(records):
    """Profile one race in source order; records are (CSV record number, row)."""
    boats, seen, previous = {}, {}, {}
    race_id = None
    for source_record, row in records:
        if None in row or any(row.get(field) is None for field in REQUIRED_COLUMNS):
            raise ValueError(f"Malformed CSV record {source_record}")
        if race_id is None:
            race_id = row["race_id"]
        if row["race_id"] != race_id:
            raise ValueError("profile_race requires a single race")
        boat = row["competitor_id"]
        if boat not in boats:
            boats[boat] = {
                "race_id": race_id,
                "competitor_id": boat,
                "rows": 0,
                "issue_counts": Counter(),
                "issue_examples": {},
                "ranges": {},
                "positive_source_interval_ms": Counter(),
                "negative_course_rows": 0,
                "rows_with_issues": 0,
                "identical_duplicate_keys": 0,
                "identical_duplicate_extra_rows": 0,
                "conflicting_duplicate_keys": 0,
                "conflicting_duplicate_rows": 0,
                "duplicate_examples": [],
            }
        stats = boats[boat]
        stats["rows"] += 1
        values, issues = inspect_row(row)
        for field, value in values.items():
            bounds = stats["ranges"].setdefault(field, [value, value])
            bounds[0], bounds[1] = min(bounds[0], value), max(bounds[1], value)
        stats["negative_course_rows"] += values.get("course_over_ground_deg", 0) < 0
        timestamp = values.get("timestamp_unix_ms")
        if timestamp is not None and race_id.strip() and boat.strip():
            key = (boat, timestamp)
            signature = hashlib.sha256(
                json.dumps(row, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).digest()
            if key not in seen:
                seen[key] = [signature, source_record, 1, False]
            else:
                entry = seen[key]
                entry[2] += 1
                entry[3] |= signature != entry[0]
            if boat in previous:
                dt = timestamp - previous[boat]
                if dt > 0:
                    stats["positive_source_interval_ms"][dt] += 1
                else:
                    issues.append("time_reversal" if dt < 0 else "repeated_time")
            previous[boat] = timestamp
        else:
            # Never bridge an unparseable timestamp or unidentified observation.
            previous.pop(boat, None)
        stats["rows_with_issues"] += bool(issues)
        stats["issue_counts"].update(issues)
        for issue in issues:
            examples = stats["issue_examples"].setdefault(issue, [])
            if len(examples) < 5:
                examples.append(source_record)
    for (boat, timestamp), (_, first_record, count, conflicting) in seen.items():
        if count < 2:
            continue
        stats = boats[boat]
        if conflicting:
            stats["conflicting_duplicate_keys"] += 1
            stats["conflicting_duplicate_rows"] += count
        else:
            stats["identical_duplicate_keys"] += 1
            stats["identical_duplicate_extra_rows"] += count - 1
        if len(stats["duplicate_examples"]) < 5:
            stats["duplicate_examples"].append(
                {
                    "timestamp_unix_ms": timestamp,
                    "first_source_record": first_record,
                    "rows": count,
                    "conflicting": conflicting,
                }
            )
    return list(boats.values())


def run_diagnostic(source, output, max_races=None):
    """Stream contiguous race blocks; fingerprint inputs and write a new report."""
    source, output = Path(source).resolve(), Path(output).resolve()
    if max_races is not None and max_races < 1:
        raise ValueError("max_races must be positive")
    if output == source or source in output.parents:
        raise ValueError("Output must be outside bronze")
    inputs = (
        "telemetry.csv.gz",
        "manifest.json",
        "data_dictionary.csv",
        "quality_report.json",
    )
    fingerprints = {}
    for name in inputs:
        with (source / name).open("rb") as stream:
            fingerprints[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    output.mkdir(parents=True, exist_ok=False)
    profiles, completed = [], set()
    with gzip.open(
        source / "telemetry.csv.gz", "rt", encoding="utf-8-sig", newline=""
    ) as stream:
        reader = csv.DictReader(stream)
        if (
            not reader.fieldnames
            or len(set(reader.fieldnames)) != len(reader.fieldnames)
            or not set(REQUIRED_COLUMNS) <= set(reader.fieldnames)
        ):
            raise ValueError("Missing or repeated telemetry columns")
        # Record 1 is the header. References count CSV records, not physical lines.
        blocks = groupby(
            enumerate(reader, start=2), key=lambda record: record[1]["race_id"]
        )
        for race_id, records in islice(blocks, max_races):
            if race_id in completed:
                raise ValueError("Noncontiguous race blocks: diagnosis aborted")
            profiles.extend(profile_race(records))
            completed.add(race_id)
    for name in inputs:
        with (source / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != fingerprints[name]:
                raise ValueError(f"Input changed during diagnosis: {name}")
    report = {
        "diagnostic_version": 1,
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source": str(source),
        "source_sha256": fingerprints,
        "source_manifest": json.loads(
            (source / "manifest.json").read_text("utf-8-sig")
        ),
        "parameters": {"max_races": max_races, "example_limit_per_boat_rule": 5},
        "scope": "all_races" if max_races is None else "first_race_blocks",
        "races": len(completed),
        "race_boat_groups": len(profiles),
        "rows_examined": sum(p["rows"] for p in profiles),
        "rows_modified": 0,
        "rows_excluded": 0,
        "profiles": profiles,
    }
    (output / "diagnostic.json").write_text(
        json.dumps(
            report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False
        )
        + "\n",
        encoding="utf-8",
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--max-races", type=int)
    args = parser.parse_args()
    result = run_diagnostic(args.source, args.output, args.max_races)
    print(
        json.dumps(
            {
                k: result[k]
                for k in (
                    "races",
                    "race_boat_groups",
                    "rows_examined",
                    "rows_modified",
                    "rows_excluded",
                )
            }
        )
    )
