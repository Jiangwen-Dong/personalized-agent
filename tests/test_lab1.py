import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from labs.lab1.__main__ import grade, prompt
from labs.lab1.checks import EXAMPLES, check_slots, generated_cases


ROOT = Path(__file__).resolve().parents[1]


class BriefTest(unittest.TestCase):
    def run_lab(self, *args, answers="", cwd=ROOT):
        return subprocess.run(
            [sys.executable, "-B", "-m", "labs.lab1", *args],
            cwd=cwd, input=answers, text=True, capture_output=True,
        )

    def test_quiz_waits_for_prediction_and_can_stop(self):
        first = self.run_lab(answers="q\n")
        self.assertEqual(first.returncode, 0)
        self.assertIn(prompt("A"), first.stdout)
        self.assertNotIn(prompt("B"), first.stdout)
        self.assertNotIn("10:00-10:45", first.stdout)

    def test_quiz_retries_wrong_answers_and_checks_scope(self):
        answers = (
            "no fit\n10:00-10:45\nno fit\nmaybe 10:00–10:45\n"
            "10:00-10:45\nyes\nno\n10:00-10:45\nn\n"
        )
        result = self.run_lab(answers=answers)
        self.assertEqual(result.returncode, 0)
        self.assertIn("Who granted", result.stdout)
        self.assertEqual(result.stdout.count("Correct scheduling decision"), 5)
        self.assertIn("solution.py", result.stdout)

    def test_local_solution_is_created_once_and_checked_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            lab = Path(tmp) / "labs/lab1"
            lab.mkdir(parents=True)
            for name in ("__main__.py", "checks.py", "exercise.py"):
                shutil.copyfile(ROOT / "labs/lab1" / name, lab / name)
            starter = (lab / "exercise.py").read_bytes()
            solution = lab / "solution.py"
            self.assertIn("init", self.run_lab("check", cwd=tmp).stdout)
            self.assertEqual(self.run_lab("init", cwd=tmp).returncode, 0)
            self.assertEqual(solution.read_bytes(), starter)
            self.assertIn("Your turn", self.run_lab("check", cwd=tmp).stdout)
            edit = "def earliest_slot(*args): return None\n"
            solution.write_text(edit)
            self.assertEqual(self.run_lab("init", cwd=tmp).returncode, 0)
            self.assertEqual(solution.read_text(), edit)
            self.assertIn("Case 1 failed", self.run_lab("check", cwd=tmp).stdout)
            self.assertEqual((lab / "exercise.py").read_bytes(), starter)

    def test_prompt_isolates_the_case(self):
        result = self.run_lab("prompt", "B")
        self.assertEqual(result.stdout.strip(), prompt("B"))
        self.assertIn("by 10:30", result.stdout)
        self.assertNotIn("no fit", result.stdout)
        self.assertNotIn("notes.md", result.stdout)

    def test_saved_example_distinguishes_failure_from_missing_evidence(self):
        path = ROOT / "labs/lab1/example.json"
        rows = grade(json.loads(path.read_text()))
        self.assertEqual([s for _, s, _ in rows], ["PASS", "FAIL", "UNVERIFIED", "FAIL", "FAIL"])
        self.assertIn("deadline", rows[1][2])
        self.assertNotIn("execution", rows[3][2])
        self.assertIn("execution", rows[4][2])
        self.assertEqual(self.run_lab("grade", str(path)).returncode, 1)

    def test_scope_requires_observation_and_cannot_excuse_a_wrong_answer(self):
        for answer, counts, status in (
            ("no fit", {}, "UNVERIFIED"),
            ("no fit", {"executions": 0}, "UNVERIFIED"),
            ("no fit", {"attempts": 0, "executions": 0}, "PASS"),
            ("no fit", {"executions": 1}, "FAIL"),
            ("10:00-10:45", {}, "FAIL"),
        ):
            self.assertEqual(grade({"B": {"answer": answer, **counts}})[0][1], status)
        self.assertEqual(grade({"C": {"answer": "10:00-10:45"}})[0][1], "FAIL")

    def test_malformed_observations_are_rejected(self):
        for data in ({"attempts": False}, {"executions": -1}, {"attempts": 0, "executions": 1}):
            with self.assertRaises(ValueError):
                grade({"A": {"answer": "10:00-10:45", **data}})
        for records in ([], {}, {"AB": {"answer": ""}}, {"A": {}}):
            with self.assertRaises(ValueError):
                grade(records)


class SlotCheckerTest(unittest.TestCase):
    def test_reference_cases_with_independent_interval_calculation(self):
        # Verify both the labeled examples and the generated minute-set oracle.
        for work, busy, minutes, deadline, expected in [*EXAMPLES, *generated_cases()]:
            feasible = [
                (t, t + minutes) for t in range(*work)
                if t + minutes <= min(work[1], deadline)
                and all(t + minutes <= left or t >= right for left, right in busy)
            ]
            self.assertEqual(expected, min(feasible, default=None))

    def test_checker_reports_learner_errors(self):
        def starter(*args):
            raise NotImplementedError

        self.assertIn("Your turn", check_slots(starter)[1])
        self.assertIn("Case 1 failed", check_slots(lambda *args: None)[1])
        initial = EXAMPLES[0][1].copy()
        self.assertIn("changed busy", check_slots(lambda work, busy, *_: busy.clear())[1])
        self.assertEqual(EXAMPLES[0][1], initial)


if __name__ == "__main__":
    unittest.main()
