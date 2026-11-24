"""Checksummed complete-race inputs, safe extraction and real CLI reproduction."""

import argparse
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from analyze_library import atomic_output
from data_bundle import build_bundle, extract_bundle
from export_silver import digest
from reproduce import reproduce
from test_library_analysis import analysis_fixture


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source, _, _ = analysis_fixture(self.root)
        self.archive = self.root / "sample.zip"
        self.bundle, self.checksum = build_bundle(self.source, self.archive, ["r"])

    def test_deterministic_roundtrip_retains_complete_race_and_original(self):
        original = digest(self.source / "telemetry.csv.gz")
        _, repeated = build_bundle(self.source, self.root / "again.zip", ["r"])
        self.assertEqual(self.checksum, repeated)
        destination = self.root / "input"
        bundle = extract_bundle(self.archive, destination, self.checksum)
        self.assertEqual(bundle["raceIds"], ["r"])
        manifest = json.loads((destination / "manifest.json").read_bytes())
        self.assertEqual(manifest["rowCounts"]["telemetry.csv.gz"], 9)
        self.assertEqual(manifest["parent_source_sha256"]["telemetry.csv.gz"], original)
        self.assertEqual(digest(self.source / "telemetry.csv.gz"), original)
        with self.assertRaisesRegex(ValueError, "ya existe"):
            extract_bundle(self.archive, destination, self.checksum)

    def test_wrong_archive_hash_is_rejected_before_writing(self):
        destination = self.root / "input"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            extract_bundle(self.archive, destination, "0" * 64)
        self.assertFalse(destination.exists())

    def test_wrong_member_hash_is_rejected_even_with_correct_archive_hash(self):
        altered = self.root / "altered.zip"
        with (
            zipfile.ZipFile(self.archive) as source,
            zipfile.ZipFile(altered, "w") as dst,
        ):
            for name in source.namelist():
                content = source.read(name)
                if name == "races.csv":
                    content = content.replace(b"route", b"xxxxx")
                dst.writestr(name, content)
        with self.assertRaisesRegex(ValueError, "Integridad"):
            extract_bundle(altered, self.root / "input", digest(altered))
        self.assertFalse((self.root / "input").exists())

    def test_unexpected_paths_are_not_extracted(self):
        altered = self.root / "paths.zip"
        with zipfile.ZipFile(self.archive) as src, zipfile.ZipFile(altered, "w") as dst:
            for name in src.namelist():
                dst.writestr(name, src.read(name))
            dst.writestr("../outside.txt", "untrusted")
        with self.assertRaisesRegex(ValueError, "rutas"):
            extract_bundle(altered, self.root / "input", digest(altered))
        self.assertFalse((self.root / "outside.txt").exists())

    def test_atomic_evidence_write_with_long_windows_parent(self):
        directory = self.root / ("p" * max(1, 199 - len(str(self.root))))
        directory.mkdir()
        target = directory / ("evidence-" + "a" * 32 + ".jsonl.gz")
        with atomic_output(target) as temporary:
            temporary.write_bytes(b"complete evidence")
        self.assertEqual(target.read_bytes(), b"complete evidence")

    def test_reproduction_runs_real_commands_and_resume_verifies_input(self):
        options = argparse.Namespace(
            bundle=self.archive,
            sha256=self.checksum,
            output=self.root / "app-data",
            skip_install=True,
            resume=False,
            workers=1,
            browser=False,
        )
        report = reproduce(options)
        self.assertEqual(report["counts"]["analysis_ready"], 1)
        self.assertIn("r.maneuvers.json", report["artifacts"])
        self.assertEqual(len(report["predictor"]["modelId"]), 64)
        with self.assertRaisesRegex(ValueError, "ya existe"):
            reproduce(options)
        options.resume = True
        original_run = subprocess.run

        def failing_predictor(command, **kwargs):
            if "experiments.predictor.pipeline" in command:
                raise subprocess.CalledProcessError(1, command)
            return original_run(command, **kwargs)

        with patch("reproduce.subprocess.run", side_effect=failing_predictor):
            with self.assertRaises(subprocess.CalledProcessError):
                reproduce(options)
        resumed = reproduce(options)
        self.assertEqual(report["artifacts"], resumed["artifacts"])
        self.assertEqual(report["predictor"], resumed["predictor"])
        source = options.output / "input/races.csv"
        source.write_bytes(source.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "modificaron"):
            reproduce(options)


if __name__ == "__main__":
    unittest.main()
