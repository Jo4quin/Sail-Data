"""Package real input tables and verify them before a clean reproduction."""

import argparse
import csv
import gzip
import io
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from connect_library import EXCLUDED_RACE, SOURCE_NAMES, table
from export_silver import digest

POC_RACES = (
    "d336b280-786c-013f-5e61-04421a259aad",  # Melilla, Race 6
    "6258aa40-7b55-013f-6a2f-04421a259aad",  # Ireland, Junior R9
)
MAX_BUNDLE_BYTES = 4 * 1024**3


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


def filtered_table(source, target, selected):
    """Keep complete races and source order; deterministic gzip and CSV output."""
    opener = gzip.open if source.name.endswith(".gz") else open
    count = 0
    with opener(source, "rt", encoding="utf-8-sig", newline="") as incoming:
        reader = csv.DictReader(incoming)
        if not reader.fieldnames or "race_id" not in reader.fieldnames:
            raise ValueError(f"Tabla sin race_id: {source.name}")
        with target.open("wb") as raw:
            stream = (
                gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0)
                if target.name.endswith(".gz")
                else raw
            )
            with io.TextIOWrapper(stream, encoding="utf-8", newline="") as outgoing:
                writer = csv.DictWriter(
                    outgoing, fieldnames=reader.fieldnames, lineterminator="\n"
                )
                writer.writeheader()
                for row in reader:
                    if row["race_id"] in selected:
                        writer.writerow(row)
                        count += 1
    return count


def build_bundle(dataset, archive, races=POC_RACES):
    dataset, archive = Path(dataset).resolve(), Path(archive).resolve()
    if archive.exists() or archive.with_suffix(".sha256").exists():
        raise ValueError("El paquete de destino ya existe; elegir otro nombre")
    metadata = table(dataset / "races.csv")
    available = {r["race_id"] for r in metadata} - {EXCLUDED_RACE}
    selected = available if races is None else set(races)
    if not selected or not selected <= available:
        raise ValueError("La selección contiene regatas inexistentes o excluidas")
    hashes = {name: digest(dataset / name) for name in SOURCE_NAMES}
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=archive.parent, prefix="bundle-") as tmp:
        directory = Path(tmp)
        counts = {}
        for name in SOURCE_NAMES:
            if name == "manifest.json":
                continue
            print(f"Empaquetando {name}", flush=True)
            counts[name] = filtered_table(dataset / name, directory / name, selected)
        manifest = dict(
            schemaVersion=1,
            datasetVersion="sail-data-reproduction-1",
            source="TracTrac historical telemetry; complete selected races",
            parent_manifest_sha256=hashes["manifest.json"],
            parent_source_sha256=hashes,
            raceIds=[r["race_id"] for r in metadata if r["race_id"] in selected],
            rowCounts=counts,
            sourceRecords="Row references belong to this subset, not its parent",
            intendedUse="Local academic reproduction; no redistribution licence granted",
        )
        write_json(directory / "manifest.json", manifest)
        bundle = dict(
            schemaVersion=1,
            raceIds=manifest["raceIds"],
            files={
                name: dict(
                    sha256=digest(directory / name),
                    bytes=(directory / name).stat().st_size,
                )
                for name in SOURCE_NAMES
            },
        )
        write_json(directory / "bundle.json", bundle)
        if hashes != {name: digest(dataset / name) for name in SOURCE_NAMES}:
            raise ValueError("La fuente cambió durante el empaquetado")
        temporary = directory / "bundle.zip"
        with zipfile.ZipFile(
            temporary, "w", compression=zipfile.ZIP_DEFLATED
        ) as output:
            for name in (*SOURCE_NAMES, "bundle.json"):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                with (
                    (directory / name).open("rb") as src,
                    output.open(info, "w") as dst,
                ):
                    shutil.copyfileobj(src, dst)
        checksum = digest(temporary)
        temporary.rename(archive)
    archive.with_suffix(".sha256").write_text(
        f"{checksum}  {archive.name}\n", encoding="utf-8"
    )
    print(f"PAQUETE: {archive}\nSHA256: {checksum}", flush=True)
    return bundle, checksum


def extract_bundle(archive, destination, expected_hash):
    archive, destination = Path(archive).resolve(), Path(destination).resolve()
    if digest(archive) != expected_hash:
        raise ValueError("El SHA-256 del ZIP no coincide; no se usarán estos datos")
    if destination.exists():
        raise ValueError("La carpeta de datos ya existe; no se sobrescribe")
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        allowed = set(SOURCE_NAMES) | {"bundle.json"}
        if len(names) != len(allowed) or set(names) != allowed:
            raise ValueError("El ZIP contiene rutas, duplicados o archivos inesperados")
        if sum(p.file_size for p in package.infolist()) > MAX_BUNDLE_BYTES:
            raise ValueError("El ZIP supera el límite de 4 GiB sin comprimir")
        if package.getinfo("bundle.json").file_size > 1024 * 1024:
            raise ValueError("Manifiesto del paquete demasiado grande")
        bundle = json.loads(package.read("bundle.json"))
        if bundle.get("schemaVersion") != 1 or set(bundle.get("files", {})) != set(
            SOURCE_NAMES
        ):
            raise ValueError("Manifiesto de paquete inválido")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            dir=destination.parent, prefix="unpack-"
        ) as tmp:
            stage = Path(tmp) / "dataset"
            stage.mkdir()
            for name in SOURCE_NAMES:
                expected = bundle["files"][name]
                if package.getinfo(name).file_size != expected.get("bytes"):
                    raise ValueError(f"Tamaño distinto del declarado: {name}")
                target = stage / name
                with package.open(name) as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                if digest(target) != expected.get("sha256"):
                    raise ValueError(f"Integridad incorrecta: {name}")
            ids = [r["race_id"] for r in table(stage / "races.csv")]
            if not ids or len(ids) != len(set(ids)) or ids != bundle.get("raceIds"):
                raise ValueError("Las regatas no coinciden con el manifiesto")
            if EXCLUDED_RACE in ids:
                raise ValueError("El paquete incluye la regata excluida")
            stage.rename(destination)
    return bundle


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument(
        "--all", action="store_true", help="Todas las regatas activas"
    )
    selection.add_argument("--race", action="append")
    args = parser.parse_args()
    try:
        build_bundle(
            args.dataset, args.output, None if args.all else args.race or POC_RACES
        )
    except (ValueError, OSError) as error:
        parser.exit(1, f"No se pudo crear el paquete: {error}\n")
