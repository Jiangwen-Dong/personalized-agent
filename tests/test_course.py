from contextlib import redirect_stdout
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from labs.__main__ import predict
from labs.course import LESSONS, execute, module_name
from labs.lessons.l03_sampling import coverage, pass_at_k
from labs.lessons.l04_authority import retry
from labs.lessons.l06_retrieval import chunks, pack
from labs.lessons.l07_planning import critical_path
from labs.lessons.l08_policy import cases, paired
from labs.lessons.l10_tokens import encode, softmax, train_bpe
from labs.plots import render


ROOT = Path(__file__).resolve().parents[1]


class CourseTest(unittest.TestCase):
    def test_catalog_and_all_standard_library_references(self):
        self.assertEqual(len(LESSONS), 21)
        for index, lesson in enumerate(LESSONS, 1):
            with self.subTest(index=index):
                self.assertIn(lesson.correct, range(1, len(lesson.choices) + 1))
                if index > 2:
                    self.assertTrue((ROOT / (module_name(index).replace(".", "/") + ".py")).is_file())
                if not lesson.torch:
                    self.assertTrue(execute(index))

    def test_prediction_can_pause_without_writing(self):
        with patch("builtins.input", return_value="q"), redirect_stdout(io.StringIO()):
            self.assertFalse(predict(LESSONS[2]))
        buffer = io.StringIO()
        with patch("builtins.input", return_value="1"), redirect_stdout(buffer):
            self.assertTrue(predict(LESSONS[2]))
        self.assertIn("Answer 3", buffer.getvalue())

    def test_private_copy_and_public_checker(self):
        with TemporaryDirectory() as root:
            def cli(*args):
                return subprocess.run(
                    [sys.executable, "-B", "-m", "labs", *args], capture_output=True, text=True,
                    cwd=root, env={**os.environ, "PYTHONPATH": str(ROOT)}, timeout=15)

            self.assertEqual(cli("3", "--work").returncode, 2)
            self.assertEqual(cli("3", "--init").returncode, 0)
            path = Path(root) / "local/labs/l03_sampling.py"
            with path.open("a") as f:
                f.write("\n# saved work\n")
            self.assertIn("Kept", cli("3", "--init").stdout)
            self.assertIn("saved work", path.read_text())
            self.assertTrue(json.loads(cli("3", "--work", "--json").stdout)["3"]["selected"]["checked"])
            with path.open("a") as f:
                f.write("\ndef experiment(): return {'coverage': [{'iid': 0}]}\n")
            broken = cli("3", "--work")
            self.assertNotEqual(broken.returncode, 0)
            self.assertIn("Distinguish iid", broken.stderr)
            self.assertEqual(cli("3").returncode, 0)
            self.assertEqual(cli("99").returncode, 2)
            self.assertEqual(cli("1", "--all").returncode, 2)

    def test_pass_at_k_all_or_none_and_retry_limit(self):
        for k in (1, 2, 5):
            self.assertEqual(pass_at_k(5, 0, k), 0)
            self.assertEqual(pass_at_k(5, 5, k), 1)
            self.assertEqual(coverage(1, k), 1)
        with self.assertRaises(ValueError):
            pass_at_k(2, 1, 3)
        calls = []

        def fail():
            calls.append(1)
            raise TimeoutError()

        with self.assertRaises(TimeoutError):
            retry(fail, attempts=3)
        self.assertEqual(len(calls), 3)

    def test_budget_dependency_and_project_isolation(self):
        self.assertEqual(pack(chunks("section"), 0), [])
        with self.assertRaises(ValueError):
            critical_path({"A": (1, ["B"]), "B": (1, ["A"])})
        self.assertFalse({c.project for c in cases("dev", 3)} & {c.project for c in cases("eval", 6)})
        with self.assertRaises(ValueError):
            paired([{"project": "A", "task": "foo"}], [])

    def test_token_edges(self):
        self.assertAlmostEqual(sum(softmax([1000, 999])), 1)
        self.assertAlmostEqual(softmax([1000, 999])[0], 1 / (1 + math.exp(-1)))
        with self.assertRaises(ValueError):
            softmax([1], 0)
        merges = train_bpe(["aaaaa", "aabb"], 8)
        for value in ("", "a", "aaaab", "abc", "🌳你好"):
            self.assertEqual(b"".join(encode(value, merges)).decode("utf-8"), value)

    def test_chart_escapes_labels_and_draws_each_point(self):
        svg = render("A & B", [{"x": 1, "<value>": 2}, {"x": 2, "<value>": 7}])
        doc = ElementTree.fromstring(svg)
        self.assertEqual(len(doc.findall(".//{*}circle")), 3)
        self.assertIn("&lt;value&gt;", svg)
