"""Export/import the exact raw inputs and labeled sessions for an ML reproduction."""

import argparse
import hashlib
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

SOURCE_NAMES = {
    "races.csv",
    "boats.csv",
    "classes.csv",
    "routes.csv",
    "control_passings.csv",
    "control_positions.csv.gz",
    "telemetry.csv.gz",
    "manifest.json",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def allowed(name):
    return (
        name in {"catalog.json", "report.json"}
        or (name.startswith("input/") and name[6:] in SOURCE_NAMES)
        or bool(re.fullmatch(r"sessions/[a-zA-Z0-9_-]{1,100}\.json", name))
    )


def export_bundle(library, archive):
    library, archive = library.resolve(), archive.resolve()
    if archive.exists():
        raise ValueError("El archivo de salida ya existe")
    catalog = read(library / "catalog.json")
    if not re.fullmatch(r"\d{1,30}", catalog["generation"]):
        raise ValueError("Generación inválida")
    generation = library / "library" / catalog["generation"]
    report = read(generation / "report.json")
    if set(report["source_sha256"]) != SOURCE_NAMES:
        raise ValueError("El entrenamiento requiere los ocho archivos fuente")
    files = {
        "catalog.json": library / "catalog.json",
        "report.json": generation / "report.json",
    }
    for name, expected in report["source_sha256"].items():
        path = Path(report["dataset"]) / name
        if digest(path) != expected:
            raise ValueError(f"Fuente modificada: {name}")
        files[f"input/{name}"] = path
    for race in catalog["races"]:
        if race["status"] != "analysis_ready":
            continue
        name = f"sessions/{race['id']}.json"
        if not allowed(name):
            raise ValueError("Identidad de regata inválida")
        path = generation / f"{race['id']}.json"
        if digest(path) != report["races"][race["id"]]["session_sha256"]:
            raise ValueError("Sesión modificada")
        files[name] = path
    manifest = {
        "schemaVersion": 1,
        "purpose": "training_inputs",
        "files": {
            name: {"sha256": digest(path), "bytes": path.stat().st_size}
            for name, path in sorted(files.items())
        },
    }
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=archive.parent) as temporary:
        staged = Path(temporary) / "bundle.zip"
        with zipfile.ZipFile(
            staged, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
        ) as output:
            for name, path in sorted(files.items()):
                output.write(path, name)
            output.writestr(
                "training-manifest.json", json.dumps(manifest, ensure_ascii=False)
            )
        # Check the bytes actually archived, including concurrent source changes.
        inspect_bundle(staged)
        staged.replace(archive)
    checksum = digest(archive)
    archive.with_suffix(archive.suffix + ".sha256").write_text(
        checksum + "\n", encoding="ascii"
    )
    return checksum


def inspect_bundle(archive):
    with zipfile.ZipFile(archive) as source:
        manifest = json.loads(source.read("training-manifest.json"))
        files = manifest["files"]
        if (
            manifest.get("schemaVersion") != 1
            or manifest.get("purpose") != "training_inputs"
        ):
            raise ValueError("Contrato de paquete inválido")
        names = source.namelist()
        if len(names) != len(set(names)) or set(names) != {
            *files,
            "training-manifest.json",
        }:
            raise ValueError("Miembros inesperados o repetidos")
        if not all(allowed(name) for name in files):
            raise ValueError("Ruta no permitida")
        if (
            not {"catalog.json", "report.json", *[f"input/{n}" for n in SOURCE_NAMES]}
            <= files.keys()
        ):
            raise ValueError("Paquete incompleto")
        if sum(source.getinfo(n).file_size for n in files) > 8 * 1024**3:
            raise ValueError("Paquete demasiado grande")
        for name, expected in files.items():
            with source.open(name) as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if (
                actual != expected["sha256"]
                or source.getinfo(name).file_size != expected["bytes"]
            ):
                raise ValueError(f"Integridad incorrecta: {name}")
    return manifest


def import_bundle(archive, output, checksum):
    archive, output = archive.resolve(), output.resolve()
    if output.exists():
        raise ValueError("La salida ya existe")
    if digest(archive) != checksum.lower():
        raise ValueError("SHA-256 del paquete incorrecto")
    manifest = inspect_bundle(archive)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        staged = Path(temporary) / "library"
        staged.mkdir()
        with zipfile.ZipFile(archive) as source:
            catalog = json.loads(source.read("catalog.json"))
            if not re.fullmatch(r"\d{1,30}", catalog["generation"]):
                raise ValueError("Generación inválida")
            generation = staged / "library" / catalog["generation"]
            generation.mkdir(parents=True)
            for name in manifest["files"]:
                target = (
                    generation / Path(name).name
                    if name.startswith("sessions/") or name == "report.json"
                    else staged / name
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                with source.open(name) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
        # Only rebase the absolute input path; raw files and label bytes are intact.
        report_path = generation / "report.json"
        report = read(report_path)
        report["dataset"] = str(output / "input")
        write(report_path, report)
        write(
            staged / "training-import.json",
            {
                "archiveSha256": checksum,
                "manifest": manifest,
                "rebasedField": "report.dataset",
                "purpose": "training_only_not_replay",
            },
        )
        staged.rename(output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    export.add_argument("--library", required=True, type=Path)
    export.add_argument("--archive", required=True, type=Path)
    restore = commands.add_parser("import")
    restore.add_argument("--archive", required=True, type=Path)
    restore.add_argument("--output", required=True, type=Path)
    restore.add_argument("--sha256", required=True)
    args = parser.parse_args()
    if args.command == "export":
        print(export_bundle(args.library, args.archive))
    else:
        print(import_bundle(args.archive, args.output, args.sha256))
