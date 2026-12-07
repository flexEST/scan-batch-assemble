import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scan_batch import plan


class ScanBatchTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "scan"
        self.source.mkdir()
        self.manifest = self.root / "manifest.csv"

    def write(self, rows, filenames=()):
        self.manifest.write_text("bundle,page,file\n" + rows, encoding="utf-8")
        for name in filenames:
            (self.source / name).touch()
        return plan(self.manifest, self.source)

    def issues(self, rows, filenames=()):
        result = self.write(rows, filenames)
        self.assertEqual("blocked", result["status"])
        self.assertEqual([], result["copies"])
        return [item["kind"] for item in result["issues"]]

    def test_ready_order_and_case(self):
        result = self.write("B,1,c.pdf\nA,2,b.png\nA,1,a.JPG\n", ("a.jpg", "b.png", "c.pdf", "notes.txt"))
        self.assertEqual("ready", result["status"])
        self.assertEqual(["A/00001.jpg", "A/00002.png", "B/00001.pdf"],
                         [item["destination"] for item in result["copies"]])
        self.assertEqual("a.jpg", result["copies"][0]["source"])

    def test_missing_and_extra(self):
        self.assertEqual(["unexpected_files", "missing_file"], self.issues("A,1,a.jpg\n", ["b.png"]))

    def test_row_collision(self):
        self.assertEqual(["duplicate_row", "conflicting_page"],
                         self.issues("A,1,a.jpg\nA,1,a.jpg\nA,1,b.jpg\n", ["a.jpg", "b.jpg"]))

    def test_reuse_and_gap(self):
        self.assertEqual(["source_reused", "missing_sequence", "missing_sequence"],
                         self.issues("A,2,a.jpg\nA,5,a.jpg\n", ["a.jpg"]))

    def test_bundle_case_conflict(self):
        self.assertEqual(["bundle_case_conflict"],
                         self.issues("A,1,a.jpg\na,2,b.png\n", ["a.jpg", "b.png"]))

    def test_case_collision(self):
        if sys.platform == "win32":
            self.skipTest("case-insensitive filesystem")
        self.assertEqual(["ambiguous_source"], self.issues("A,1,a.jpg\n", ["a.jpg", "A.JPG"]))

    def test_symlink_and_directory(self):
        if sys.platform == "win32":
            self.skipTest("requires symlink privileges")
        (self.source / "a.jpg").symlink_to(self.root / "absent")
        (self.source / "b.jpg").mkdir()
        self.assertEqual(["missing_file", "missing_file"], self.issues("A,1,a.jpg\nA,2,b.jpg\n"))

    def test_path_traversal(self):
        with self.assertRaisesRegex(ValueError, "invalid manifest row"):
            self.write("A,1,../a.jpg\n")

    def test_cli_exit_codes_and_read_only(self):
        self.write("A,1,a.jpg\n", ["a.jpg"])
        command = [sys.executable, str(Path(__file__).resolve().parents[1] / "scan_batch.py"),
                   str(self.manifest), str(self.source)]
        def run():
            return subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(0, run().returncode)
        self.assertEqual(["a.jpg"], sorted(p.name for p in self.source.iterdir()))
        (self.source / "a.jpg").unlink()
        missed = run()
        self.assertEqual(1, missed.returncode)
        self.assertEqual("missing_file", json.loads(missed.stdout)["issues"][0]["kind"])
        self.manifest.write_text("bad,header\n")
        self.assertEqual(2, run().returncode)


if __name__ == "__main__":
    unittest.main()
