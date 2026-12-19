import tempfile
import unittest
from pathlib import Path

import smartextract


class DiscoverVolumesTests(unittest.TestCase):
    def test_single_rar(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "backup.rar"
            archive.touch()
            self.assertEqual(smartextract.discover_volumes(archive), [archive.resolve()])

    def test_part_volumes_are_sorted_numerically(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for number in range(1, 11):
                (root / f"media.part{number}.rar").touch()
            volumes = smartextract.discover_volumes(root / "media.part1.rar")
            self.assertEqual(
                [p.name for p in volumes],
                [f"media.part{n}.rar" for n in range(1, 11)],
            )

    def test_missing_part_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "media.part1.rar").touch()
            (root / "media.part3.rar").touch()
            with self.assertRaisesRegex(ValueError, "Missing RAR volume"):
                smartextract.discover_volumes(root / "media.part1.rar")

    def test_selecting_middle_part_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "media.part1.rar").touch()
            (root / "media.part2.rar").touch()
            with self.assertRaisesRegex(ValueError, "first volume"):
                smartextract.discover_volumes(root / "media.part2.rar")

    def test_legacy_rar_volumes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "backup.rar").touch()
            (root / "backup.r00").touch()
            (root / "backup.r01").touch()
            volumes = smartextract.discover_volumes(root / "backup.rar")
            self.assertEqual(
                [p.name for p in volumes],
                ["backup.rar", "backup.r00", "backup.r01"],
            )

    def test_legacy_gap_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "backup.rar").touch()
            (root / "backup.r00").touch()
            (root / "backup.r02").touch()
            with self.assertRaisesRegex(ValueError, "Missing legacy"):
                smartextract.discover_volumes(root / "backup.rar")

    def test_default_output_removes_part1_suffix(self):
        archive = Path("/archives/movie.part1.rar")
        self.assertEqual(smartextract.default_output_path(archive).name, "movie_extracted")


class SafeMemberPathTests(unittest.TestCase):
    def test_normal_names_are_allowed(self):
        for name in ("folder/file.txt", "folder\\file.txt", "README.txt"):
            with self.subTest(name=name):
                smartextract.validate_member_name(name)

    def test_unsafe_names_are_rejected(self):
        for name in (
            "../evil.txt",
            "..\\evil.txt",
            "C:\\Windows\\evil.dll",
            "\\\\server\\share\\evil.txt",
            "folder:stream",
            "NUL.txt",
        ):
            with self.subTest(name=name):
                with self.assertRaises(RuntimeError):
                    smartextract.validate_member_name(name)


if __name__ == "__main__":
    unittest.main()
