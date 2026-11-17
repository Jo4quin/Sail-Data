"""Run an unmodified Git snapshot of Joaco's pipeline and export a local session."""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from export_silver import digest, export_session

FRONTEND = Path(__file__).resolve().parents[1]
REPOSITORY = FRONTEND.parent


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPOSITORY), *args])


def snapshot_backend(ref):
    commit = git("rev-parse", "--verify", f"{ref}^{{commit}}").decode().strip()
    directory = FRONTEND / ".local/backend" / commit
    paths = (
        git("ls-tree", "-r", "--name-only", commit, "sail_data").decode().splitlines()
    )
    if "sail_data/pipeline.py" not in paths:
        raise ValueError(f"El commit {commit[:7]} no contiene sail_data/pipeline.py")
    for name in paths:
        if not name.startswith("sail_data/") or ".." in Path(name).parts:
            raise ValueError("Ruta inesperada en el snapshot")
        target = directory / name
        content = git("show", f"{commit}:{name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != content:
            target.write_bytes(content)
    return directory, commit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--max-races", type=int, default=1)
    parser.add_argument(
        "--backend-ref",
        default="HEAD",
        help="Commit o referencia del pipeline (por defecto: HEAD de esta copia)",
    )
    parser.add_argument(
        "--silver",
        type=Path,
        help="Reuse a completed silver output instead of running the pipeline",
    )
    args = parser.parse_args()
    if not 1 <= args.max_races <= 5:
        parser.error("Usá entre 1 y 5 regatas para la conexión inicial")
    dataset = args.dataset.resolve()
    if not dataset.is_dir():
        parser.error(f"No existe la carpeta del dataset: {dataset}")
    started = time.monotonic()
    commit = None
    if args.silver:
        silver = args.silver.resolve()
        backend, candidate = snapshot_backend(args.backend_ref)
        metadata = json.loads((silver / "report.json").read_text(encoding="utf-8-sig"))
        hashes = metadata.get("code_sha256", {})
        if hashes and all(
            digest(backend / "sail_data" / name) == value
            for name, value in hashes.items()
        ):
            commit = candidate
    else:
        backend, commit = snapshot_backend(args.backend_ref)
        silver = FRONTEND / ".local/silver" / f"{commit[:12]}-{time.time_ns()}"
        silver.parent.mkdir(parents=True, exist_ok=True)
        print(
            f"1/2 Procesando {args.max_races} regata(s) con el backend sin modificar, commit {commit[:12]}",
            flush=True,
        )
        env = {**os.environ, "PYTHONPATH": str(backend)}
        subprocess.run(
            [
                sys.executable,
                "-m",
                "sail_data.pipeline",
                str(dataset),
                str(silver),
                "--max-races",
                str(args.max_races),
            ],
            cwd=backend,
            env=env,
            check=True,
        )
    print("2/2 Preparando los datos reales para la interfaz", flush=True)
    output = FRONTEND / ".local/session.json"
    result = export_session(dataset, silver, output, backend_commit=commit)
    connection = {
        "dataset": str(dataset),
        "silver": str(silver),
        "backend_commit": commit,
        "python": sys.version,
        "elapsed_seconds": round(time.monotonic() - started, 2),
        **result,
    }
    (FRONTEND / ".local/connection.json").write_text(
        json.dumps(connection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Conectadas {result['races']} regatas, {result['boats']} barcos y {result['counts']['exported_points']} posiciones."
    )
    print(
        "Ejecutá npm run dev y abrí http://127.0.0.1:5173. Si ya estaba iniciado, reinicialo."
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"No se pudo conectar el dataset: {error}", file=sys.stderr)
        sys.exit(1)
