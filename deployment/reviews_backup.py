"""Back up reviews while the service is stopped; restore only to a new directory."""

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024
NAME = re.compile(r"[a-zA-Z0-9_-]{1,100}\.json")


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def validate_json(content):
    def invalid_constant(value):
        raise ValueError(f"Constante JSON no válida: {value}")

    return json.loads(content.decode("utf-8"), parse_constant=invalid_constant)


def backup(source, archive):
    if not source.is_dir():
        raise ValueError("No existe el directorio de revisiones")
    files = {}
    for path in sorted(source.iterdir()):
        if path.is_symlink() or not path.is_file() or not NAME.fullmatch(path.name):
            raise ValueError(
                f"Entrada inesperada; revisar con el servicio detenido: {path.name}"
            )
        if path.stat().st_size > MAX_FILE:
            raise ValueError("Revisión demasiado grande")
        content = path.read_bytes()
        validate_json(content)
        files[path.name] = content
        if len(files) > 1000 or sum(map(len, files.values())) > MAX_TOTAL:
            raise ValueError("El respaldo excede los límites documentados")
    manifest = {
        "schemaVersion": 1,
        "files": {name: sha256(data) for name, data in files.items()},
    }
    # Exclusive creation: an older backup is never overwritten.
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
        for name, content in files.items():
            bundle.writestr("reviews/" + name, content)
        bundle.writestr("manifest.json", json.dumps(manifest).encode("utf-8"))
    return {"files": len(files), "sha256": sha256(archive.read_bytes())}


def restore(archive, target, expected_sha256):
    if target.exists() or target.is_symlink():
        raise ValueError("La restauración exige un directorio nuevo")
    if archive.stat().st_size > MAX_TOTAL + MAX_FILE:
        raise ValueError("El archivo de respaldo es demasiado grande")
    raw = archive.read_bytes()
    if sha256(raw) != expected_sha256.lower():
        raise ValueError("El ZIP no coincide con el SHA-256 esperado")
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        names = [entry.filename for entry in entries]
        if len(names) != len(set(names)) or len(names) > 1001:
            raise ValueError("Entradas duplicadas o demasiados archivos")
        if (
            any(entry.file_size > MAX_FILE for entry in entries)
            or sum(e.file_size for e in entries) > MAX_TOTAL
        ):
            raise ValueError("El respaldo excede los límites documentados")
        manifest = validate_json(bundle.read("manifest.json"))
        if manifest.get("schemaVersion") != 1 or not isinstance(
            manifest.get("files"), dict
        ):
            raise ValueError("Manifiesto inválido")
        if any(not NAME.fullmatch(name) for name in manifest["files"]):
            raise ValueError("Nombre de revisión inválido")
        if set(names) != {
            "manifest.json",
            *("reviews/" + name for name in manifest["files"]),
        }:
            raise ValueError("El respaldo contiene rutas inesperadas")
        files = {}
        for name, digest in manifest["files"].items():
            content = bundle.read("reviews/" + name)
            if sha256(content) != digest:
                raise ValueError("Integridad de revisión incorrecta")
            validate_json(content)
            files[name] = content
    # Validate every entry before creating the destination; no extractall/traversal.
    target.mkdir(parents=True, exist_ok=False)
    for name, content in files.items():
        with (target / name).open("xb") as output:
            output.write(content)
    return {"files": len(files), "sha256": expected_sha256.lower()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("backup")
    create.add_argument("--source", type=Path, required=True)
    create.add_argument("--archive", type=Path, required=True)
    recover = sub.add_parser("restore")
    recover.add_argument("--archive", type=Path, required=True)
    recover.add_argument("--target", type=Path, required=True)
    recover.add_argument("--sha256", required=True)
    args = parser.parse_args()
    try:
        result = (
            backup(args.source, args.archive)
            if args.command == "backup"
            else restore(args.archive, args.target, args.sha256)
        )
        print(json.dumps(result))
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Respaldo/restauración incompletos: {error}\n")
