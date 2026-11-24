"""Training transport preserves labels and rejects tampered/unsafe archives."""

import importlib.util
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "deployment/training_bundle.py"
spec = importlib.util.spec_from_file_location("training_bundle", SCRIPT)
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


class TrainingBundleTests(unittest.TestCase):
    def test_exact_inputs_move_without_recomputing_labels_or_overwriting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            raw, library = root / "raw", root / "source"
            raw.mkdir()
            generation = library / "library/123"
            generation.mkdir(parents=True)
            for name in bundle.SOURCE_NAMES:
                (raw / name).write_bytes((name + " 日本").encode())
            session = generation / "race.json"
            session.write_bytes(b'{"label":1.25}')
            catalog = {
                "generation": "123",
                "races": [{"id": "race", "status": "analysis_ready"}],
            }
            bundle.write(library / "catalog.json", catalog)
            report = {
                "dataset": str(raw),
                "source_sha256": {
                    name: bundle.digest(raw / name) for name in bundle.SOURCE_NAMES
                },
                "races": {"race": {"session_sha256": bundle.digest(session)}},
            }
            bundle.write(generation / "report.json", report)
            archive, restored = root / "inputs.zip", root / "restored"
            checksum = bundle.export_bundle(library, archive)
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                bundle.import_bundle(archive, restored, "0" * 64)
            self.assertFalse(restored.exists())
            bundle.import_bundle(archive, restored, checksum)
            self.assertEqual(
                (restored / "library/123/race.json").read_bytes(), session.read_bytes()
            )
            imported = bundle.read(restored / "library/123/report.json")
            self.assertEqual(imported, {**report, "dataset": str(restored / "input")})
            for name, sha in report["source_sha256"].items():
                self.assertEqual(bundle.digest(restored / "input" / name), sha)
            with self.assertRaisesRegex(ValueError, "ya existe"):
                bundle.import_bundle(archive, restored, checksum)
            broken = root / "broken.zip"
            with zipfile.ZipFile(archive) as src, zipfile.ZipFile(broken, "w") as dst:
                for name in src.namelist():
                    dst.writestr(
                        name,
                        b"altered" if name == "sessions/race.json" else src.read(name),
                    )
            with self.assertRaisesRegex(ValueError, "Integridad"):
                bundle.import_bundle(broken, root / "bad", bundle.digest(broken))
            self.assertFalse((root / "bad").exists())
            with zipfile.ZipFile(root / "unsafe.zip", "w") as dst:
                dst.writestr(
                    "training-manifest.json",
                    json.dumps(
                        {
                            "schemaVersion": 1,
                            "purpose": "training_inputs",
                            "files": {"../outside": {}},
                        }
                    ),
                )
                dst.writestr("../outside", "untrusted")
            with self.assertRaisesRegex(ValueError, "Ruta"):
                bundle.import_bundle(
                    root / "unsafe.zip",
                    root / "bad",
                    bundle.digest(root / "unsafe.zip"),
                )
            self.assertFalse((root / "outside").exists())
