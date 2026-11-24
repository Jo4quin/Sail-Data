"""Measure a cold historical preparation without changing the domain algorithms.

macOS/Linux: sample RSS of each stage's process tree with ps. This is an observed
peak, not a guaranteed instantaneous peak or a sum of uniquely owned pages.
"""

import argparse
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend/scripts"))
from connect_library import ROOT, SOURCE_NAMES
from export_silver import digest
from reproduce import source_hashes


def tree_rss(table, root_pid):
    """Sum only this stage and its descendants, not other user processes."""
    rows = [
        tuple(map(int, line.split())) for line in table.splitlines() if line.strip()
    ]
    members = {root_pid}
    while True:
        more = {pid for pid, parent, _ in rows if parent in members}
        if more <= members:
            break
        members.update(more)
    return sum(rss * 1024 for pid, _, rss in rows if pid in members)


def sample_rss(pid):
    table = subprocess.check_output(
        ["ps", "-axo", "pid=,ppid=,rss="], encoding="utf-8", timeout=10
    )
    return tree_rss(table, pid)


def measured_stage(command, log, *, interval=0.5):
    started = time.monotonic()
    peak, samples, errors = 0, 0, 0
    with log.open("w", encoding="utf-8") as stream:
        process = subprocess.Popen(
            list(map(str, command)),
            cwd=ROOT,
            stdout=stream,
            stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
            start_new_session=True,
        )
        try:
            while True:
                try:
                    peak = max(peak, sample_rss(process.pid))
                    samples += 1
                except (OSError, ValueError, subprocess.SubprocessError):
                    errors += 1
                if process.poll() is not None:
                    break
                time.sleep(interval)
        except BaseException:
            # Only this stage's new process group, including its workers.
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
            raise
    return dict(
        command=list(map(str, command)),
        seconds=round(time.monotonic() - started, 3),
        returncode=process.returncode,
        observed_peak_tree_rss_bytes=peak if samples else None,
        memory_samples=samples,
        memory_sample_errors=errors,
        log=log.name,
    )


def save(path, value):
    temporary = path.with_suffix(".partial")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def benchmark(dataset, output, workers=1):
    dataset, output = Path(dataset).resolve(), Path(output).resolve()
    if platform.system() not in {"Darwin", "Linux"}:
        raise ValueError("La medición de memoria usa ps: ejecutar en macOS o Linux")
    if workers not in (1, 2):
        raise ValueError("workers debe ser 1 o 2")
    if output.exists() or dataset == output or dataset in output.parents:
        raise ValueError("Elegir una salida nueva fuera del dataset")
    node = shutil.which("node")
    if not node:
        raise ValueError("Se necesita Node para verificar los contratos")
    # Fail before starting a long run if memory inspection is not permitted.
    if sample_rss(os.getpid()) <= 0:
        raise ValueError("No se pudo medir RSS del proceso")
    inputs = {name: digest(dataset / name) for name in SOURCE_NAMES}
    code = source_hashes()
    code["deployment/benchmark_history.py"] = digest(Path(__file__))
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, encoding="utf-8"
    ).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=ROOT, encoding="utf-8"
    ).strip()
    report = dict(
        schema_version=1,
        status="running",
        started_utc=datetime.now(timezone.utc).isoformat(),
        commit=commit,
        clean_checkout=not bool(dirty),
        source_sha256=code,
        input_sha256=inputs,
        dataset=str(dataset),
        workers=workers,
        runtime=dict(
            python=platform.python_version(),
            node=subprocess.check_output([node, "--version"], encoding="utf-8").strip(),
            platform=platform.platform(),
            logical_cpus=os.cpu_count(),
        ),
        memory_method=dict(
            unit="bytes",
            sampling_interval_seconds=0.5,
            scope="stage process plus live descendants; excludes benchmark coordinator",
            limits="Observed peak; brief spikes may be missed; shared RSS may be counted twice",
        ),
        scope="cold GPS, fleet analysis, maneuvers and integrity checks; no ML or browser",
        stages={},
    )
    output.mkdir(parents=True)
    path = output / "benchmark-report.json"
    save(path, report)
    scripts = ROOT / "frontend/scripts"
    local = output / "library-output"
    py = sys.executable
    stages = [
        (
            "gps_and_legs",
            [
                py,
                scripts / "connect_library.py",
                "--dataset",
                dataset,
                "--output",
                local,
            ],
        ),
        (
            "fleet_analysis",
            [
                py,
                scripts / "analyze_library.py",
                "--output",
                local,
                "--references",
                ROOT / "frontend/config/upwind-references.json",
                "--workers",
                workers,
            ],
        ),
        ("maneuvers", [py, scripts / "prepare_maneuvers.py", "--output", local]),
        (
            "verify_contracts",
            [
                node,
                scripts / "verify_library.mjs",
                "--output",
                local,
                "--require-maneuvers",
            ],
        ),
        (
            "verify_evidence",
            [py, scripts / "verify_library_analysis.py", "--output", local],
        ),
    ]
    try:
        for name, command in stages:
            print(f"MIDIENDO {name}; registro: {output / (name + '.log')}", flush=True)
            result = measured_stage(command, output / f"{name}.log")
            report["stages"][name] = result
            save(path, report)
            print(
                f"{name}: {result['seconds']} s, RSS {result['observed_peak_tree_rss_bytes']} bytes",
                flush=True,
            )
            if result["returncode"]:
                raise RuntimeError(f"Falló {name}; ver {result['log']}")
        final_code = source_hashes()
        final_code["deployment/benchmark_history.py"] = digest(Path(__file__))
        if code != final_code or inputs != {
            n: digest(dataset / n) for n in SOURCE_NAMES
        }:
            raise ValueError("Cambió código o dataset durante la medición")
        catalog = json.loads((local / "catalog.json").read_bytes())
        directory = local / "library" / catalog["generation"]
        details = json.loads((directory / "report.json").read_bytes())
        report.update(
            status="completed",
            counts=dict(Counter(r["status"] for r in catalog["races"])),
            races=len(catalog["races"]),
            events=len({r["eventId"] for r in catalog["races"]}),
            analysis_errors=details["analysis_errors"],
            generation=catalog["generation"],
            artifacts={p.name: digest(p) for p in sorted(directory.glob("*.json"))},
            measured_seconds=sum(s["seconds"] for s in report["stages"].values()),
            memory_measurement_complete=all(
                s["memory_samples"] and not s["memory_sample_errors"]
                for s in report["stages"].values()
            ),
        )
    except BaseException as exc:
        report.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        report["finished_utc"] = datetime.now(timezone.utc).isoformat()
        save(path, report)
    print(f"MEDICIÓN COMPLETA: {path}", flush=True)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    benchmark(args.dataset, args.output, args.workers)
