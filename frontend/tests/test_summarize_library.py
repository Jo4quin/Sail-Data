import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import analyze_library
import summarize_library
from connect_library import build_library
from export_silver import digest
from test_library_analysis import analysis_fixture


class SummaryLibraryTests(unittest.TestCase):
    def test_publication_preserves_replay_and_old_generation(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, local, config = analysis_fixture(Path(temporary))
            build_library(source, local)
            with patch.object(
                analyze_library, "ProcessPoolExecutor", ThreadPoolExecutor
            ):
                analyze_library.analyze_library(local, config, workers=1)
            before = json.loads((local / "catalog.json").read_bytes())
            old_file = local / "library" / before["generation"] / "r.json"
            old_hash = digest(old_file)
            old_session = json.loads(old_file.read_bytes())
            source_hash = digest(source / "telemetry.csv.gz")
            result = summarize_library.summarize_library(local)
            after = json.loads((local / "catalog.json").read_bytes())
            new_file = local / "library" / after["generation"] / "r.json"
            new_session = json.loads(new_file.read_bytes())
            self.assertEqual(new_session, old_session)
            self.assertNotEqual(after["generation"], before["generation"])
            self.assertEqual(digest(old_file), old_hash)
            self.assertEqual(digest(source / "telemetry.csv.gz"), source_hash)
            self.assertEqual(digest(new_file), result["races"]["r"]["session_sha256"])
            leg = new_session["races"][0]["legSummary"]["boats"][0]["legs"][0]
            self.assertEqual(leg["durationS"], 40)
            self.assertEqual(leg["coverage"], 1)
            self.assertEqual(leg["passageRank"], 1)

    def test_failed_refresh_leaves_catalog_unchanged(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, local, _ = analysis_fixture(Path(temporary))
            build_library(source, local)
            before = (local / "catalog.json").read_bytes()
            with patch.object(
                summarize_library,
                "build_leg_summary",
                side_effect=ValueError("interrupted"),
            ):
                with self.assertRaisesRegex(ValueError, "interrupted"):
                    summarize_library.summarize_library(local)
            self.assertEqual((local / "catalog.json").read_bytes(), before)
