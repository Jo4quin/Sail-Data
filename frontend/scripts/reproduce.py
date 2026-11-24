"""Prepare and verify the application from a checksummed real-data bundle."""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from connect_library import ROOT, SOURCE_NAMES
from data_bundle import extract_bundle, write_json
from export_silver import digest


def source_hashes():
    paths = [
        *(ROOT / "sail_data").glob("*.py"),
        *(ROOT / "frontend/scripts").glob("*.py"),
        *(ROOT / "frontend/scripts").glob("*.mjs"),
        *(ROOT / "frontend/src").glob("*"),
        ROOT / "frontend/package.json",
        ROOT / "frontend/package-lock.json",
        ROOT / "frontend/index.html",
        ROOT / "requirements-dev.txt",
        *(ROOT / "frontend/config").glob("*.json"),
        ROOT / "frontend/playwright.reproduction.config.mjs",
        ROOT / "frontend/tests/reproduction.e2e.mjs",
        *(ROOT / "experiments/predictor").glob("*.py"),
        ROOT / "experiments/predictor/requirements.txt",
        *(ROOT / "experiments/predictor/results").glob("*.json"),
    ]
    return {
        str(p.relative_to(ROOT)).replace("\\", "/"): digest(p) for p in sorted(paths)
    }


def reproduce(args):
    if sys.version_info < (3, 12):
        raise ValueError("Se necesita Python 3.12 o posterior")
    if not args.skip_install and sys.prefix == sys.base_prefix:
        raise ValueError(
            "Crear .venv y ejecutar con su Python; no se instala globalmente"
        )
    node = shutil.which("node")
    if not node:
        raise ValueError("Falta Node.js 22.16 o posterior (recomendado: 24)")
    node_version = subprocess.check_output(
        [node, "--version"], encoding="utf-8"
    ).strip()
    major, minor, *_ = map(int, node_version.lstrip("v").split("."))
    if (major, minor) < (22, 16):
        raise ValueError("Node.js debe ser 22.16 o posterior")
    config = json.loads(
        (ROOT / "frontend/config/reproduction-bundle.json").read_text(encoding="utf-8")
    )
    expected = args.sha256 or config["sha256"]
    if not re.fullmatch(r"[a-fA-F0-9]{64}", expected):
        raise ValueError("El SHA-256 debe tener 64 dígitos hexadecimales")
    expected = expected.lower()
    if digest(args.bundle) != expected:
        raise ValueError("El ZIP no coincide con el SHA-256 esperado")
    output = args.output.resolve()
    checkpoint = output / "reproduction-progress.json"
    code = source_hashes()
    signature = hashlib.sha256(
        json.dumps(
            [expected, code, platform.python_version(), node_version], sort_keys=True
        ).encode()
    ).hexdigest()
    progress = dict(signature=signature, completed={}, bundle_sha256=expected)
    if args.resume:
        progress = json.loads(checkpoint.read_text(encoding="utf-8"))
        if progress.get("signature") != signature:
            raise ValueError(
                "Cambió el paquete, código o runtime; usar una salida nueva"
            )
    elif output.exists():
        raise ValueError(
            "La salida ya existe; usar --resume o elegir otra con --output"
        )
    else:
        output.mkdir(parents=True)
        write_json(checkpoint, progress)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    env["SAIL_DATA_DIR"] = str(output)
    frontend = ROOT / "frontend"

    def run(command, cwd=ROOT):
        print(
            "EJECUTANDO: " + subprocess.list2cmdline(list(map(str, command))),
            flush=True,
        )
        subprocess.run(list(map(str, command)), cwd=cwd, env=env, check=True)

    def stage(name, command):
        if name in progress["completed"]:
            print(f"REUTILIZANDO etapa completa: {name}", flush=True)
            return
        started = time.monotonic()
        run(command)
        progress["completed"][name] = dict(seconds=round(time.monotonic() - started, 2))
        write_json(checkpoint, progress)

    if not args.skip_install:
        run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "-r",
                ROOT / "requirements-dev.txt",
                "-r",
                ROOT / "experiments/predictor/requirements.txt",
            ]
        )
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            raise ValueError("Falta npm; instalar la distribución completa de Node.js")
        npm_command = (
            [node, Path(npm).parent / "node_modules/npm/bin/npm-cli.js"]
            if os.name == "nt"
            else [npm]
        )
        run([*npm_command, "ci", "--no-audit", "--no-fund"], frontend)
    dataset = output / "input"
    if "extract" not in progress["completed"]:
        # Reuse only an extraction with its validated manifest already persisted.
        if not dataset.exists():
            bundle = extract_bundle(args.bundle, dataset, expected)
            write_json(output / "input-bundle.json", bundle)
        elif not (output / "input-bundle.json").exists():
            raise ValueError("Extracción interrumpida; usar una salida nueva")
        progress["completed"]["extract"] = dict(seconds=0)
        write_json(checkpoint, progress)
    bundle = json.loads((output / "input-bundle.json").read_text(encoding="utf-8"))
    for name in SOURCE_NAMES:
        if digest(dataset / name) != bundle["files"][name]["sha256"]:
            raise ValueError(f"Se modificaron los datos extraídos: {name}")
    py = sys.executable
    scripts = frontend / "scripts"
    stage(
        "gps_and_legs",
        [py, scripts / "connect_library.py", "--dataset", dataset, "--output", output],
    )
    stage(
        "fleet_analysis",
        [
            py,
            scripts / "analyze_library.py",
            "--output",
            output,
            "--references",
            frontend / "config/upwind-references.json",
            "--workers",
            args.workers,
        ],
    )
    catalog = json.loads((output / "catalog.json").read_text(encoding="utf-8"))
    analyzed = {r["id"] for r in catalog["races"] if r["status"] == "analysis_ready"}
    required = set(config["raceIds"]) if expected == config["sha256"] else set()
    if not analyzed or not required <= analyzed:
        del progress["completed"]["fleet_analysis"]
        write_json(checkpoint, progress)
        raise ValueError(
            "No se obtuvo el análisis esperado; revisar el reporte y reintentar con --resume"
        )
    stage("maneuvers", [py, scripts / "prepare_maneuvers.py", "--output", output])
    # Automatic refresh tolerates failure to keep existing replay data usable.
    # A complete release must instead fail visibly and allow a retry via --resume.
    run([py, "-m", "experiments.predictor.pipeline", "--library", output])
    predictor = json.loads((output / "predictor/current.json").read_bytes())
    # Always repeat integrity checks, even when resuming a completed run.
    run(
        [
            node,
            scripts / "verify_library.mjs",
            "--output",
            output,
            "--require-maneuvers",
        ]
    )
    run([py, scripts / "verify_library_analysis.py", "--output", output])
    run([node, scripts / "build.mjs"])
    catalog = json.loads((output / "catalog.json").read_text(encoding="utf-8"))
    if set(bundle["raceIds"]) != {r["id"] for r in catalog["races"]}:
        raise ValueError("El catálogo no contiene exactamente las regatas del paquete")
    if args.browser:
        cli = frontend / "node_modules/@playwright/test/cli.js"
        run([node, cli, "install", "chrome"], frontend)
        run(
            [node, cli, "test", "--config", "playwright.reproduction.config.mjs"],
            frontend,
        )
    if code != source_hashes():
        raise ValueError("Cambió el código durante la reproducción")
    directory = output / "library" / catalog["generation"]
    git = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, encoding="utf-8"
    )
    report = dict(
        schemaVersion=1,
        commit=git.stdout.strip() if git.returncode == 0 else None,
        source_sha256=code,
        bundle_sha256=expected,
        runtime=dict(
            python=platform.python_version(),
            node=node_version,
            platform=platform.platform(),
        ),
        stages=progress["completed"],
        browser_verified=args.browser,
        predictor=dict(
            modelId=predictor["modelId"],
            modelName=predictor["modelName"],
            run=predictor["run"],
            decision=predictor["review"],
            races=len(predictor["races"]),
            windows=sum(r["windows"] for r in predictor["races"].values()),
            manifestSha256=digest(output / "predictor/current.json"),
        ),
        counts={
            s: sum(r["status"] == s for r in catalog["races"])
            for s in ("analysis_ready", "gps_ready", "unavailable")
        },
        artifacts={
            p.name: digest(p)
            for p in sorted(directory.glob("*.json"))
            if p.name not in ("catalog.json", "report.json")
        },
    )
    write_json(output / "reproduction-report.json", report)
    print(
        f"REPRODUCCIÓN VERIFICADA: {len(catalog['races'])} regatas.\nInforme: {output / 'reproduction-report.json'}",
        flush=True,
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument(
        "--sha256", help="Por defecto, checksum del paquete POC documentado"
    )
    parser.add_argument("--output", type=Path, default=ROOT / "frontend/.local")
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--skip-install", action="store_true")
    parser.add_argument(
        "--browser",
        action="store_true",
        help="Instalar Chrome y verificar el flujo real",
    )
    options = parser.parse_args()
    try:
        reproduce(options)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Reproducción incompleta: {error}\n")
