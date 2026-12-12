import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "session_log.py"


class SessionLogTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.state = Path(scratch.name) / "state"
        self.log = self.state / "sessions.jsonl"

    def cli(self, *args, payload=None, check=True):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--state-dir", str(self.state), *args],
            input=json.dumps(payload) if payload is not None else "",
            text=True,
            capture_output=True,
            check=check,
        )

    def hook(self, event, session_id="thread-1", **payload):
        return self.cli("hook", payload={"hook_event_name": event, "session_id": session_id, **payload})

    def read_rows(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_completed_run_records_only_allowed_metadata(self):
        start = self.hook(
            "SessionStart",
            source="startup",
            model="gpt-example",
            transcript_path="/private/canary",
            cwd="/private/workspace",
            prompt="Private canary text",
        )
        end = self.hook("SessionEnd", transcript_path="/private/canary")
        self.assertEqual(start.stdout + end.stdout, "")
        row, = self.read_rows()
        self.assertEqual(row["client"], "codex")
        self.assertEqual(row["model"], "gpt-example")
        self.assertGreaterEqual(row["duration_seconds"], 0)
        self.assertNotIn("canary", self.log.read_text())
        self.assertNotIn("workspace", self.log.read_text())
        self.assertEqual(stat.S_IMODE(self.state.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.log.stat().st_mode), 0o600)

    def test_duplicate_hooks_are_idempotent_and_resume_is_a_new_run(self):
        self.hook("SessionStart", source="startup", model="gpt-original")
        self.hook("SessionStart", source="startup", model="gpt-duplicate")
        self.hook("SessionStart", source="compact")
        pending = self.state / "thread-1.pending"
        previous_state = pending.read_text()
        self.hook("SessionEnd")
        pending.write_text(previous_state)
        self.hook("SessionEnd")
        self.hook("SessionEnd")
        self.hook("SessionStart", source="resume")
        self.hook("SessionEnd")
        original, resumed = self.read_rows()
        self.assertEqual(original["model"], "gpt-original")
        self.assertEqual(original["session_id"], resumed["session_id"])
        self.assertNotEqual(original["run_id"], resumed["run_id"])
        self.assertEqual(resumed["start_source"], "resume")

    def test_clear_and_fork_are_captured(self):
        for source in ("clear", "fork"):
            self.hook("SessionStart", source, source=source)
            self.hook("SessionEnd", source)
        self.assertEqual([row["start_source"] for row in self.read_rows()], ["clear", "fork"])

    def test_interrupted_cleanup_with_overlapping_sessions(self):
        self.hook("SessionStart", "first", source="startup")
        self.hook("SessionStart", "second", source="startup")
        self.hook("SessionEnd", "second")
        self.cli("rate", "up")
        self.hook("SessionStart", "third", source="startup")
        pending = self.state / "third.pending"
        before_cleanup = pending.read_text()
        self.hook("SessionEnd", "first")
        self.hook("SessionEnd", "third")
        pending.write_text(before_cleanup)
        self.hook("SessionEnd", "third")
        runs = [json.loads(line) for line in self.cli("list").stdout.splitlines()]
        self.assertEqual([run["session_id"] for run in runs], ["third", "first", "second"])
        self.assertEqual(runs[-1]["outcome"], "usable")
        self.assertFalse(pending.exists())
        self.assertNotIn("log_offset", self.log.read_text())

    def test_malformed_pending_record_is_preserved_for_recovery(self):
        self.hook("SessionStart", source="startup")
        pending = self.state / "thread-1.pending"
        broken = json.dumps({"session_id": "thread-1"})
        pending.write_text(broken)
        result = self.cli(
            "hook", payload={"hook_event_name": "SessionEnd", "session_id": "thread-1"}, check=False
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Invalid pending session metadata", result.stderr)
        self.assertEqual(pending.read_text(), broken)
        self.assertEqual(self.read_rows(), [])

    def test_late_feedback_and_unrated_runs(self):
        for session_id in ("first", "second"):
            self.hook("SessionStart", session_id, source="startup")
            self.hook("SessionEnd", session_id)
        first, second = self.read_rows()
        self.cli("rate", "up", "--run", first["run_id"], "--category", "research")
        self.cli("rate", "down", "--run", first["run_id"])

        newest, older = [json.loads(line) for line in self.cli("list").stdout.splitlines()]
        self.assertEqual(newest["run_id"], second["run_id"])
        self.assertIsNone(newest["outcome"])
        self.assertEqual(older["outcome"], "unusable")
        self.assertEqual(older["task_category"], "research")

        self.assertEqual(self.cli("rate", "up", "--run", "", check=False).returncode, 1)
        self.assertEqual(len(self.read_rows()), 4)
        self.cli("rate", "up")
        newest = json.loads(self.cli("list", "--limit", "1").stdout)
        self.assertEqual(newest["run_id"], second["run_id"])
        self.assertEqual(newest["outcome"], "usable")

    def test_invalid_session_id_cannot_create_a_pending_file(self):
        result = self.cli(
            "hook",
            payload={"hook_event_name": "SessionStart", "session_id": "../escape", "source": "startup"},
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertFalse(self.state.exists())

    def test_rating_preserves_a_valid_last_line_without_a_newline(self):
        self.hook("SessionStart", source="startup")
        self.hook("SessionEnd")
        self.log.write_bytes(self.log.read_bytes().rstrip(b"\n"))
        self.cli("rate", "up")
        self.assertEqual(len(self.read_rows()), 2)
        self.assertEqual(json.loads(self.cli("list").stdout)["outcome"], "usable")

    def test_malformed_log_is_reported_without_mutating_it(self):
        self.state.mkdir(mode=0o700)
        self.log.write_text('{}\n')
        self.log.chmod(0o600)
        result = self.cli("rate", "up", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Invalid log record", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(self.log.read_text(), '{}\n')

    def test_hook_does_not_follow_temporary_or_pending_links(self):
        self.state.mkdir(mode=0o700)
        target = self.state.parent / "other"
        target.write_text("unrelated")
        (self.state / "thread-1.tmp").symlink_to(target)
        self.hook("SessionStart", source="startup")
        self.assertEqual(target.read_text(), "unrelated")
        pending = self.state / "thread-1.pending"
        pending.rename(self.state.parent / "moved")
        pending.symlink_to(self.state.parent / "moved")
        result = self.cli(
            "hook", payload={"hook_event_name": "SessionEnd", "session_id": "thread-1"}, check=False
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.read_rows(), [])


if __name__ == "__main__":
    unittest.main()
