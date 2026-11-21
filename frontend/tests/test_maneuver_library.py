"""Verify publication against source telemetry, including retained local reviews."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import prepare_maneuvers as preparation
from connect_library import build_library
from export_silver import digest
from summarize_library import summarize_library
from test_library_analysis import analysis_fixture


class ManeuverLibraryTests(unittest.TestCase):
    def test_publication_cache_and_summaries_keep_replay_and_reviews(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, local, _ = analysis_fixture(Path(temporary))
            catalog, _ = build_library(source, local)
            before = (local / "library" / catalog["generation"] / "r.json").read_bytes()
            (local / "reviews").mkdir()
            review = local / "reviews/r.json"
            review.write_text('{"sentinel":"review"}', encoding="utf-8")
            report = preparation.prepare_library(local)
            current = local / "library" / report["generation"]
            evidence = current / "r.maneuvers.json"
            self.assertEqual((current / "r.json").read_bytes(), before)
            self.assertEqual(digest(evidence), report["races"]["r"]["maneuver_sha256"])
            data = json.loads(evidence.read_bytes())
            self.assertEqual(data["events"], [])
            self.assertEqual(data["raceId"], "r")
            with patch.object(
                preparation, "process_race", side_effect=AssertionError("cache missed")
            ):
                cached = preparation.prepare_library(local)
            self.assertEqual(cached["races"]["r"]["maneuver_sha256"], digest(evidence))
            summary = summarize_library(local)
            self.assertEqual(
                digest(local / "library" / summary["generation"] / "r.maneuvers.json"),
                digest(evidence),
            )
            self.assertEqual(json.loads(review.read_bytes()), {"sentinel": "review"})

    def test_failed_calculation_does_not_publish_incomplete_generation(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, local, _ = analysis_fixture(Path(temporary))
            build_library(source, local)
            pointer = local / "catalog.json"
            before = pointer.read_bytes()
            with patch.object(
                preparation,
                "build_maneuver_analysis",
                side_effect=ValueError("bad evidence"),
            ):
                with self.assertRaisesRegex(ValueError, "bad evidence"):
                    preparation.prepare_library(local)
            self.assertEqual(pointer.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
