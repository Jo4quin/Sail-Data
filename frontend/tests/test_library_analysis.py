"""Exercise per-race reference selection and real preparation-to-analysis publication."""

import csv
import gzip
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyze_library as analysis
from connect_library import build_library
from verify_library_analysis import verify_race


def analysis_fixture(root):
    source = root / "source"
    source.mkdir()
    base = 1786881600000
    tables = {
        "races.csv": [
            dict(
                race_id="r",
                event_id="e",
                route_id="route",
                race_name="Regata ceñida",
                event_name="Campeonato náutico 日本",
                race_start_utc="2026-08-16T12:00:00Z",
            )
        ],
        "boats.csv": [dict(race_id="r", competitor_id="a", class_id="c")],
        "classes.csv": [dict(race_id="r", class_id="c", class_name="Optimist")],
        "routes.csv": [
            dict(
                race_id="r",
                route_id="route",
                sequence=i,
                control_id=c,
                positioned_item_ids=c,
                control_short_name=c,
            )
            for i, c in enumerate(["start", "finish"])
        ],
        "control_passings.csv": [
            dict(
                race_id="r",
                competitor_id="a",
                sequence=i,
                control_id=c,
                timestamp_unix_ms=base + i * 40000,
            )
            for i, c in enumerate(["start", "finish"])
        ],
        "control_positions.csv.gz": [
            dict(
                race_id="r",
                positioned_item_id=c,
                timestamp_unix_ms=base + t * 1000,
                latitude=i * 0.001,
                longitude=0,
            )
            for i, c in enumerate(["start", "finish"])
            for t in range(0, 41, 5)
        ],
        "telemetry.csv.gz": [
            dict(
                race_id="r",
                competitor_id="a",
                timestamp_unix_ms=base + t * 1000,
                latitude=t * 0.00001,
                longitude=0,
                speed_kmh=4,
            )
            for t in range(0, 41, 5)
        ],
    }
    for name, rows in tables.items():
        opener = gzip.open if name.endswith(".gz") else open
        with opener(source / name, "wt", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    (source / "manifest.json").write_text("{}", encoding="utf-8")
    config = root / "references.json"
    config.write_text(
        json.dumps(
            {"default": {"leg_index": 0, "confirmation": "Ceñida confirmada 日本"}},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return source, root / "local", config


class AnalysisTests(unittest.TestCase):
    def test_missing_telemetry_does_not_block_publication_of_valid_race(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, local, config = analysis_fixture(Path(temporary))
            with (source / "races.csv").open(encoding="utf-8", newline="") as stream:
                metadata = next(csv.DictReader(stream))
            with (source / "races.csv").open(
                "a", encoding="utf-8", newline=""
            ) as stream:
                csv.DictWriter(stream, fieldnames=metadata.keys()).writerow(
                    {**metadata, "race_id": "missing", "race_name": "Sin GPS"}
                )
            initial, initial_report = build_library(source, local)
            self.assertNotIn("missing", initial_report["races"])
            old = local / "library" / initial["generation"] / "r.json"
            old_bytes = old.read_bytes()

            with patch.object(analysis, "ProcessPoolExecutor", ThreadPoolExecutor):
                report = analysis.analyze_library(local, config, workers=1)

            catalog = json.loads((local / "catalog.json").read_bytes())
            directory = local / "library" / catalog["generation"]
            entries = {r["id"]: r for r in catalog["races"]}
            self.assertNotEqual(catalog["generation"], initial["generation"])
            self.assertEqual(entries["r"]["status"], "analysis_ready")
            self.assertEqual(entries["missing"]["status"], "unavailable")
            self.assertIn("Sin telemetría", entries["missing"]["reason"])
            self.assertEqual(
                report["races"]["missing"]["analysis_error"],
                entries["missing"]["reason"],
            )
            self.assertEqual(report["analysis_errors"], {"missing": "Sin telemetría"})
            self.assertEqual(report["counts"]["analysis_ready"], 1)
            self.assertEqual(report["counts"]["unavailable"], 1)
            self.assertEqual(
                json.loads((directory / "report.json").read_bytes()), report
            )
            self.assertFalse((directory / "missing.json").exists())
            verify_race(directory / "r.json", report["races"]["r"])
            self.assertEqual(old.read_bytes(), old_bytes)

    def test_confirmation_is_required_and_per_race_override_wins(self):
        with self.assertRaises(ValueError):
            analysis.reference_for({}, "r")
        with self.assertRaises(ValueError):
            analysis.reference_for(
                {"default": {"leg_index": True, "confirmation": "yes"}}, "r"
            )
        config = {
            "default": {"leg_index": 0, "confirmation": "all first upwind"},
            "races": {"r": {"leg_index": 2, "confirmation": "reviewed exception"}},
        }
        self.assertEqual(analysis.reference_for(config, "r")["leg_index"], 2)
        self.assertEqual(analysis.reference_for(config, "other")["leg_index"], 0)

    def test_real_pipeline_publishes_one_race_without_changing_source_or_prior_generation(
        self,
    ):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, local, config = analysis_fixture(root)
            before = {p.name: analysis.digest(p) for p in source.iterdir()}
            initial, _ = build_library(source, local)
            old = local / "library" / initial["generation"] / "r.json"
            old_bytes = old.read_bytes()
            with patch.object(analysis, "ProcessPoolExecutor", ThreadPoolExecutor):
                report = analysis.analyze_library(local, config, workers=1)
            self.assertEqual(report["analysis_errors"], {})
            checked = verify_race(
                local / "library" / report["generation"] / "r.json",
                report["races"]["r"],
            )
            self.assertEqual(checked["points"], report["races"]["r"]["points"])
            self.assertEqual(report["counts"]["analysis_ready"], 1)
            self.assertEqual(report["counts"]["gps_ready"], 0)
            self.assertEqual(old.read_bytes(), old_bytes)
            current = json.loads(
                (local / "library" / report["generation"] / "r.json").read_text(
                    encoding="utf-8"
                )
            )["races"][0]
            self.assertEqual(current["analysis"]["reference"]["leg_index"], 0)
            self.assertTrue(
                any(w["fromDeg"] is not None for w in current["backendWind"])
            )
            self.assertTrue(
                all(p["gainM"] is None for b in current["boats"] for p in b["points"])
            )
            self.assertEqual(
                before, {p.name: analysis.digest(p) for p in source.iterdir()}
            )
            predictor_pointer = local / "predictor" / "current.json"
            predictor_bytes = predictor_pointer.read_bytes()
            predictor = json.loads(predictor_bytes)
            self.assertEqual(predictor["generation"], report["generation"])
            self.assertEqual(predictor["monitor"]["decision"], "waiting_for_new_races")
            self.assertEqual(
                predictor["monitor"]["races"]["r"],
                {"labeled": 0, "predicted": 0, "maeM": None},
            )
            # A rerun uses completed evidence rather than recalculating; unknown IDs cannot publish.
            with (
                patch.object(analysis, "ProcessPoolExecutor", ThreadPoolExecutor),
                patch.object(
                    analysis,
                    "prepare_analysis",
                    side_effect=AssertionError("must reuse"),
                ),
            ):
                reused = analysis.analyze_library(local, config, workers=1)
            self.assertEqual(reused["analysis_errors"], {})
            self.assertEqual(predictor_pointer.read_bytes(), predictor_bytes)
            pointer = (local / "catalog.json").read_bytes()
            with self.assertRaises(ValueError):
                analysis.analyze_library(local, config, only=["missing"])
            self.assertEqual((local / "catalog.json").read_bytes(), pointer)

    def test_interrupted_cache_rewrite_preserves_published_generations(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, local, config = analysis_fixture(Path(temporary))
            build_library(source, local)
            with patch.object(analysis, "ProcessPoolExecutor", ThreadPoolExecutor):
                first = analysis.analyze_library(local, config, workers=1)
                published = local / "library" / first["generation"] / "r.json"
                original = published.read_bytes()
                old_evidence = Path(first["races"]["r"]["evidence_file"])
                evidence_bytes = old_evidence.read_bytes()
                cache_session = next(
                    (local / "analysis-cache").glob("*/r/session.json")
                ).resolve()
                self.assertTrue(published.samefile(cache_session))
                # Force recalculation of a previously published, hardlinked cache.
                saved = cache_session.with_name("report.json")
                result = json.loads(saved.read_text(encoding="utf-8"))
                result["session_sha256"] = "needs-recalculation"
                saved.write_text(json.dumps(result), encoding="utf-8")
                write = Path.write_bytes

                def interrupted(path, content):
                    if (
                        path.parent == cache_session.parent
                        and "session.json" in path.name
                    ):
                        write(path, b"{")
                        raise OSError("interrupted session write")
                    return write(path, content)

                with patch.object(Path, "write_bytes", interrupted):
                    failed = analysis.analyze_library(local, config, workers=1)
                self.assertIn(
                    "interrupted session write", failed["analysis_errors"]["r"]
                )
                self.assertEqual(published.read_bytes(), original)
                self.assertEqual(cache_session.read_bytes(), original)
                self.assertEqual(old_evidence.read_bytes(), evidence_bytes)
                self.assertEqual(
                    (local / "library" / failed["generation"] / "r.json").read_bytes(),
                    original,
                )
                self.assertFalse(list(cache_session.parent.glob("*.partial")))
                recovered = analysis.analyze_library(local, config, workers=1)
                self.assertEqual(recovered["analysis_errors"], {})
                self.assertEqual(published.read_bytes(), original)
                self.assertFalse(published.samefile(cache_session))
                # Old evidence remains verifiable even after a successful recomputation.
                verify_race(published, first["races"]["r"])
                verify_race(
                    local / "library" / recovered["generation"] / "r.json",
                    recovered["races"]["r"],
                )

    def test_incomplete_cache_is_recalculated(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, local, config = analysis_fixture(Path(temporary))
            build_library(source, local)
            with patch.object(analysis, "ProcessPoolExecutor", ThreadPoolExecutor):
                result = analysis.analyze_library(local, config, workers=1)
                cache = next((local / "analysis-cache").glob("*/r"))
                for damage in ("report", "session", "evidence"):
                    with self.subTest(damage=damage):
                        if damage == "report":
                            (cache / "report.json").write_bytes(b"{")
                        elif damage == "session":
                            (cache / "session.json").unlink()
                        else:
                            Path(result["races"]["r"]["evidence_file"]).unlink()
                        result = analysis.analyze_library(local, config, workers=1)
                        self.assertEqual(result["analysis_errors"], {})
                        verify_race(
                            local / "library" / result["generation"] / "r.json",
                            result["races"]["r"],
                        )

    def test_library_round_trips_with_cp1252_default(self):
        # Emulate Windows without UTF-8 mode, including pathlib's "locale" marker.
        with patch(
            "io.text_encoding",
            side_effect=lambda encoding, stacklevel=2: (
                "cp1252" if encoding in (None, "locale") else encoding
            ),
        ):
            self.test_real_pipeline_publishes_one_race_without_changing_source_or_prior_generation()
