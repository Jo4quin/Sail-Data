"""Reviews survive recovery without replacing existing data or trusting ZIP paths."""

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "deployment"))
from reviews_backup import backup, restore, sha256


class ReviewsBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "reviews"
        self.source.mkdir()
        self.content = json.dumps(
            {"author": "Joaquín 日本", "revision": 2}, ensure_ascii=False
        ).encode("utf-8")
        (self.source / "race.json").write_bytes(self.content)
        self.archive = self.root / "backup.zip"

    def test_roundtrip_preserves_utf8_bytes_and_never_overwrites_backup_or_target(self):
        result = backup(self.source, self.archive)
        target = self.root / "restored"
        self.assertEqual(restore(self.archive, target, result["sha256"]), result)
        self.assertEqual((target / "race.json").read_bytes(), self.content)
        with self.assertRaises(FileExistsError):
            backup(self.source, self.archive)
        with self.assertRaisesRegex(ValueError, "nuevo"):
            restore(self.archive, target, result["sha256"])
        self.assertEqual((self.source / "race.json").read_bytes(), self.content)

    def test_checksum_and_member_digest_fail_before_creating_destination(self):
        result = backup(self.source, self.archive)
        target = self.root / "restored"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            restore(self.archive, target, "0" * 64)
        altered = self.root / "altered.zip"
        with zipfile.ZipFile(self.archive) as src, zipfile.ZipFile(altered, "w") as dst:
            for name in src.namelist():
                dst.writestr(
                    name, b"{}" if name == "reviews/race.json" else src.read(name)
                )
        with self.assertRaisesRegex(ValueError, "Integridad"):
            restore(altered, target, sha256(altered.read_bytes()))
        self.assertFalse(target.exists())
        self.assertNotEqual(result["sha256"], sha256(altered.read_bytes()))

    def test_extra_paths_and_partial_files_are_rejected(self):
        backup(self.source, self.archive)
        with zipfile.ZipFile(self.archive, "a") as dst:
            dst.writestr("../outside.json", b"{}")
        target = self.root / "restored"
        with self.assertRaisesRegex(ValueError, "rutas"):
            restore(self.archive, target, sha256(self.archive.read_bytes()))
        self.assertFalse(target.exists())
        self.assertFalse((self.root / "outside.json").exists())
        (self.source / "pending.partial").write_bytes(b"{")
        with self.assertRaisesRegex(ValueError, "detenido"):
            backup(self.source, self.root / "new.zip")

    def test_non_json_numeric_constants_do_not_become_valid_backups(self):
        (self.source / "race.json").write_bytes(b'{"value":NaN}')
        with self.assertRaisesRegex(ValueError, "JSON"):
            backup(self.source, self.archive)
        self.assertFalse(self.archive.exists())


if __name__ == "__main__":
    unittest.main()
