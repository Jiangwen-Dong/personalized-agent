"""Store opt-in session metadata and human feedback in a local JSONL file."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4


TASK_CATEGORIES = ("research", "writing", "coding", "planning", "admin", "other")
START_SOURCES = ("startup", "resume", "clear", "fork")
SESSION_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
MODEL_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{0,127}")


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@contextmanager
def open_log(state_dir):
    state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    if state_dir.is_symlink() or state_dir.stat().st_mode & 0o077:
        raise ValueError("Use a private state directory (mode 700).")

    fd = os.open(
        state_dir / "sessions.jsonl",
        os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW,
        0o600,
    )
    with os.fdopen(fd, "a+", encoding="utf-8", newline="") as log:
        info = os.fstat(log.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("Use a private regular log file (mode 600).")
        fcntl.flock(log, fcntl.LOCK_EX)
        yield log


def read_records(log, offset=0):
    # A pending run can only have been appended after its start position.
    if offset and os.pread(log.fileno(), 1, offset - 1) != b"\n":
        offset = 0
    log.seek(offset)
    for line in log:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            raise ValueError(f"Invalid log record at byte {offset}.") from None
        if not isinstance(row, dict) or not isinstance(row.get("run_id"), str):
            raise ValueError(f"Invalid log record at byte {offset}.")
        if row.get("type") == "feedback":
            if row.get("outcome") not in ("usable", "unusable"):
                raise ValueError(f"Invalid feedback at byte {offset}.")
        elif row.get("type") != "session":
            raise ValueError(f"Unknown log record at byte {offset}.")
        yield row
        offset += len(line.encode("utf-8"))


def append_record(log, record):
    end = log.seek(0, os.SEEK_END)
    if end and os.pread(log.fileno(), 1, end - 1) != b"\n":
        log.write("\n")
    log.write(json.dumps({"schema_version": 1, **record}, separators=(",", ":")) + "\n")
    log.flush()
    os.fsync(log.fileno())


def save_pending(pending, session_id, source, model, offset):
    record = {
        "type": "session",
        "client": "codex",
        "session_id": session_id,
        "run_id": uuid4().hex,
        "start_source": source,
        "model": model if isinstance(model, str) and MODEL_SLUG.fullmatch(model) else None,
        "started_at": timestamp(),
        "log_offset": offset,
    }
    temporary = NamedTemporaryFile("w", dir=pending.parent, suffix=".pending", delete=False)
    try:
        with temporary:
            json.dump(record, temporary)
        os.replace(temporary.name, pending)
    except BaseException:
        Path(temporary.name).unlink(missing_ok=True)
        raise


def load_pending(pending, session_id):
    fd = os.open(pending, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, encoding="utf-8") as start:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Expected a regular pending file.")
        record = json.load(start)
    if not isinstance(record, dict) or record.get("session_id") != session_id:
        raise ValueError("Pending session does not match the end event.")
    offset = record.pop("log_offset", 0)
    if not isinstance(offset, int) or not 0 <= offset <= sys.maxsize:
        raise ValueError("Invalid pending log position.")
    try:
        started_at = datetime.fromisoformat(record["started_at"])
        if started_at.tzinfo is None or not isinstance(record["run_id"], str):
            raise ValueError
        fields = ("type", "client", "session_id", "run_id", "start_source", "model", "started_at")
        record = {key: record[key] for key in fields}
        if record["type"] != "session" or record["client"] != "codex":
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("Invalid pending session metadata.") from None
    return record, started_at, offset


def record_hook(state_dir, payload):
    event = payload.get("hook_event_name")
    if event not in ("SessionStart", "SessionEnd"):
        return
    source = payload.get("source")
    if event == "SessionStart" and source not in START_SOURCES:
        return

    session_id = payload.get("session_id")
    if not isinstance(session_id, str) or not SESSION_ID.fullmatch(session_id):
        raise ValueError("Invalid Codex session ID.")
    pending = state_dir / f"{session_id}.pending"

    with open_log(state_dir) as log:
        if pending.is_symlink():
            raise ValueError("Refusing a linked pending file.")
        if event == "SessionStart":
            if not pending.exists():
                save_pending(pending, session_id, source, payload.get("model"), log.seek(0, os.SEEK_END))
            return

        if not pending.exists():
            return
        record, started_at, offset = load_pending(pending, session_id)
        ended_at = timestamp()
        elapsed = datetime.fromisoformat(ended_at) - started_at
        record.update(ended_at=ended_at, duration_seconds=max(0, elapsed.total_seconds()))
        # A retry after an append and before state cleanup must reuse the same run ID.
        if not any(row["run_id"] == record["run_id"] for row in read_records(log, offset)):
            append_record(log, record)
        pending.unlink()


def completed_runs(log):
    runs = {}
    for row in read_records(log):
        run_id = row["run_id"]
        if row["type"] == "session":
            runs[run_id] = {**row, "outcome": None, "task_category": None}
        elif row["type"] == "feedback" and run_id in runs:
            runs[run_id]["outcome"] = row["outcome"]
            if "task_category" in row:
                runs[run_id]["task_category"] = row["task_category"]
    return runs


def main():
    os.umask(0o077)
    state_root = Path(os.environ.get("XDG_STATE_HOME", ""))
    if not state_root.is_absolute():
        state_root = Path.home() / ".local" / "state"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=state_root / "personalized-agent")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("hook", help="Consume a Codex lifecycle event on stdin.")
    listing = commands.add_parser("list", help="Show recent completed runs with feedback.")
    listing.add_argument("--limit", type=int, default=10)
    rating = commands.add_parser("rate", help="Rate the most recent completed run or a named run.")
    rating.add_argument("vote", choices=("up", "down"))
    rating.add_argument("--run", help="Run ID from the list command.")
    rating.add_argument("--category", choices=TASK_CATEGORIES)
    args = parser.parse_args()

    try:
        if args.command == "hook":
            payload = json.load(sys.stdin)
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON hook object.")
            record_hook(args.state_dir, payload)
            return

        with open_log(args.state_dir) as log:
            runs = completed_runs(log)
            if args.command == "list":
                if args.limit < 1:
                    raise ValueError("Limit must be positive.")
                for row in list(runs.values())[-args.limit:][::-1]:
                    print(json.dumps(row))
                return

            run_id = args.run if args.run is not None else next(reversed(runs), None)
            if run_id not in runs:
                raise ValueError("No matching completed run. Use the list command to find one.")
            feedback = {
                "type": "feedback",
                "run_id": run_id,
                "outcome": "usable" if args.vote == "up" else "unusable",
                "rated_at": timestamp(),
            }
            if args.category:
                feedback["task_category"] = args.category
            append_record(log, feedback)
        print(f"Recorded {feedback['outcome']} for {run_id}.")
    except (OSError, ValueError) as error:
        parser.exit(1, f"session-log: {error}\n")


if __name__ == "__main__":
    main()
