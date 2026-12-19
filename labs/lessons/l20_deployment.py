"""An interrupted transaction, process restart, cancellation and stale-client retry."""

from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event

from personal_agent.models import Cancelled, Guide
from personal_agent.runtime import respond
from personal_agent.store import Conflict, Store


# The child owns this disposable database. It exits before COMMIT.
CRASH = """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute("BEGIN IMMEDIATE")
db.execute("UPDATE chats SET plan='partial', version=version+1")
os._exit(17)
"""


def experiment():
    with TemporaryDirectory() as root:
        s = Store(root)
        chat = s.create()
        s.close()
        path = Path(root) / "agent.sqlite3"
        child = subprocess.run([sys.executable, "-B", "-c", CRASH, str(path)], timeout=10, check=False)
        if child.returncode != 17:
            raise RuntimeError("The test child did not reach its interruption point.")
        s = Store(root)
        recovered = s.snapshot(chat)
        cancel = Event()
        events = []

        def stop_after_tool(event):
            events.append(event["type"])
            if event["type"] == "tool":
                cancel.set()

        try:
            respond(s, Guide(), chat, 1, "Plan a release", emit=stop_after_tool, cancel=cancel)
        except Cancelled:
            pass
        clean = not s.snapshot(chat)["turns"] and not s.snapshot(chat)["plan"]
        respond(s, Guide(), chat, 1, "Plan a release")
        s.close()
        s = Store(root)
        try:
            respond(s, Guide(), chat, 1, "Plan a release")
            rejected = False
        except Conflict:
            rejected = True
        final = s.snapshot(chat)
        s.close()
        # Try a schema upgrade on a private backup and roll back the DDL.
        db = sqlite3.connect(path)
        backup = sqlite3.connect(":memory:")
        db.backup(backup)
        db.close()
        backup.execute("BEGIN")
        backup.execute("ALTER TABLE chats ADD COLUMN trial TEXT")
        backup.rollback()
        reverted = "trial" not in [row[1] for row in backup.execute("PRAGMA table_info(chats)")]
        backup.close()
        return {"crash_recovered": recovered["version"] == 1 and recovered["plan"] is None,
                "events_before_cancel": events, "cancelled_cleanly": clean, "stale_retry_rejected": rejected,
                "turns_after_restart": len(final["turns"]), "plan": bool(final["plan"]), "migration_reverted": reverted}


def check(data):
    if data["events_before_cancel"] != ["model", "tool"] or data["turns_after_restart"] != 1:
        raise AssertionError("A retry should have one visible effect.")
    if not all(data[key] for key in ("crash_recovered", "cancelled_cleanly", "stale_retry_rejected",
                                     "plan", "migration_reverted")):
        raise AssertionError("Check rollback, cancellation and version checks.")
