"""Offline unit and command-line integration tests using synthetic paths."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import review_changes as rc

SCRIPT = Path(__file__).with_name("review_changes.py")


def cli(*args, data=b""):
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *args],
                          input=data, capture_output=True, check=False)


class ReviewTests(unittest.TestCase):
    def test_demo_finds_missing_test_docs_and_removed_test(self):
        report = rc.review(rc.parse_manifest(rc.DEMO))
        self.assertEqual(report["record_count"], 2)
        self.assertEqual([item["id"] for item in report["review_questions"]],
                         ["code-without-test-change", "test-removed", "code-without-doc-change"])

    def test_balanced_change_has_no_questions(self):
        raw = b"M\0src/cart.py\0M\0tests/test_cart.py\0M\0README.md\0"
        report = rc.review(rc.parse_manifest(raw))
        self.assertFalse(report["review_questions"])
        self.assertEqual([len(report["groups"][name]) for name in rc.CATEGORIES], [1, 1, 1, 0])

    def test_rename_between_categories_counts_both_sides(self):
        report = rc.review(rc.parse_manifest(b"R100\0tests/old item.py\0src/new item.py\0"))
        groups = report["groups"]
        self.assertEqual(groups["code"][0]["from"], "tests/old item.py")
        self.assertEqual(groups["tests"][0]["to"], "src/new item.py")
        self.assertIn("test-removed", [item["id"] for item in report["review_questions"]])

    def test_pure_renames_do_not_clear_missing_review_questions(self):
        raw = b"M\0src/cart.py\0R100\0tests/old.py\0tests/new.py\0R100\0docs/old.md\0docs/new.md\0"
        report = rc.review(rc.parse_manifest(raw))
        self.assertEqual([item["id"] for item in report["review_questions"]],
                         ["code-without-test-change", "code-without-doc-change"])

    def test_changed_renames_can_clear_path_based_questions(self):
        raw = b"M\0src/cart.py\0R85\0tests/old.py\0tests/new.py\0R95\0docs/old.md\0docs/new.md\0"
        self.assertFalse(rc.review(rc.parse_manifest(raw))["review_questions"])

    def test_copy_does_not_count_as_a_removal(self):
        report = rc.review(rc.parse_manifest(b"C99\0tests/old.py\0src/new.py\0"))
        self.assertFalse(report["groups"]["tests"])
        self.assertNotIn("test-removed", [item["id"] for item in report["review_questions"]])

    def test_git_conflicts_and_incomplete_input_fail_closed(self):
        for raw in (b"M\tapp.py\n", b"R100\0old.py\0", b"X\0a.py\0", b"U\0a.py\0", b"M\0\0"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                rc.parse_manifest(raw)

    def test_odd_path_is_preserved_in_json_and_escaped_in_text(self):
        raw = b"M\0src/name\nwith \xff\x1b.py\0"
        report = rc.review(rc.parse_manifest(raw))
        self.assertEqual(report["groups"]["code"][0]["path"].encode("utf-8", "surrogateescape"), raw[2:-1])
        text = rc.render_text(report)
        self.assertIn(r"\u001b", text)
        self.assertNotIn("\x1b", text)

    def test_exit_codes_and_json(self):
        ok = cli("--demo", "--format", "json")
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(json.loads(ok.stdout)["record_count"], 2)
        self.assertEqual(cli("--demo", "--strict").returncode, 1)
        self.assertEqual(cli("--strict").returncode, 0)
        self.assertEqual(cli(data=b"bad manifest").returncode, 2)

    def test_explicit_file_and_file_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.bin"
            path.write_bytes(b"A\0docs/updates.md\0")
            result = cli("--file", str(path), "--format", "json")
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["groups"]["docs"][0]["status"], "A")
            self.assertEqual(cli("--file", str(path.with_name("absent"))).returncode, 2)

    @unittest.skipUnless(shutil.which("git"), "Git not installed")
    def test_staged_manifest_from_real_local_git(self):
        with tempfile.TemporaryDirectory() as folder:
            def git(*args):
                return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True).stdout
            git("init", "--quiet")
            root = Path(folder)
            (root / "example module.py").write_text("answer = 42\n", encoding="utf-8")
            (root / "test_example.py").write_text("assert 42 == 42\n", encoding="utf-8")
            (root / "README.md").write_text("# Sample\n", encoding="utf-8")
            git("add", "--", "example module.py", "test_example.py", "README.md")
            result = cli("--format", "json", "--strict", data=git("diff", "--cached", "--name-status", "-z"))
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(report["record_count"], 3)
            self.assertEqual(report["groups"]["code"][0]["path"], "example module.py")


if __name__ == "__main__":
    unittest.main()
