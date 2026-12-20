"""Private SQLite state. All reads for a model come from one authorized snapshot."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import threading
import time
from uuid import uuid4

from .tools import checklist, documents


SCHEMA = """
CREATE TABLE IF NOT EXISTS chats (
    id TEXT PRIMARY KEY, project TEXT NOT NULL, purpose TEXT NOT NULL,
    memory INTEGER NOT NULL, version INTEGER NOT NULL DEFAULT 1, epoch INTEGER NOT NULL DEFAULT 1,
    plan TEXT, updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS turns (
    id INTEGER PRIMARY KEY AUTOINCREMENT, chat TEXT NOT NULL REFERENCES chats ON DELETE CASCADE,
    epoch INTEGER NOT NULL, prompt TEXT NOT NULL, answer TEXT NOT NULL, model TEXT NOT NULL,
    report TEXT NOT NULL, draft TEXT, rating INTEGER, created INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS turns_chat ON turns(chat, id);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, chat TEXT NOT NULL REFERENCES chats ON DELETE CASCADE,
    name TEXT NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT NOT NULL, key TEXT NOT NULL COLLATE NOCASE,
    value TEXT NOT NULL, revision INTEGER NOT NULL, updated INTEGER NOT NULL,
    UNIQUE(project, key)
);
PRAGMA user_version=1;
"""


class Conflict(ValueError):
    """The client or model used a snapshot that has since changed."""


def clean(value, size, multiline=False):
    if (type(value) is not str or len(value) > size or not value.strip()
            or any(not c.isprintable() and not (multiline and c in "\r\n\t") for c in value)):
        raise ValueError(f"Use 1–{size} characters of plain text.")
    return value.strip()


def number(n):
    if type(n) is not int or not 0 < n < 2**63:
        raise ValueError("Expected a positive integer.")
    return n


def flag(value):
    if type(value) is not bool:
        raise ValueError("Expected true or false.")
    return value


def now():
    return time.time_ns() // 1_000_000


class Store:
    def __init__(self, directory=None):
        self.lock = threading.RLock()
        path = ":memory:"
        if directory is not None:
            folder = Path(directory).expanduser()
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            if folder.stat().st_mode & 0o077:
                raise ValueError("Choose a private data directory with permissions 0700.")
            path = folder / "agent.sqlite3"
        self.persistent = directory is not None
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA secure_delete=ON")
        if self.db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
            self.db.close()
            raise ValueError("Database is from another version. Keep a backup and use a compatible build.")
        self.db.executescript(SCHEMA)

    def close(self):
        with self.lock:
            self.db.close()

    @contextmanager
    def transaction(self):
        with self.lock:
            with self.db as db:
                db.execute("BEGIN IMMEDIATE")
                yield db

    def create(self, project="Personal", purpose="General", memory=False):
        identity = uuid4().hex
        with self.transaction() as db:
            db.execute("INSERT INTO chats(id, project, purpose, memory, updated) VALUES(?,?,?,?,?)",
                       (identity, clean(project, 60), clean(purpose, 100), flag(memory), now()))
        return identity

    def list_chats(self):
        with self.lock:
            return [dict(r) for r in self.db.execute("""
                SELECT id, project, purpose, updated,
                   (SELECT substr(prompt,1,72) FROM turns WHERE chat=chats.id ORDER BY id LIMIT 1) AS title
                FROM chats ORDER BY updated DESC, rowid DESC
            """)]

    def _chat(self, identity, version=None):
        row = self.db.execute("SELECT * FROM chats WHERE id=?", (clean(identity, 32),)).fetchone()
        if not row:
            raise ValueError("Chat no longer exists.")
        if version is not None and row["version"] != number(version):
            raise Conflict("This chat changed. Reload before trying again.")
        return dict(row)

    def check_version(self, identity, version):
        with self.lock:
            self._chat(identity, number(version))

    def inspect(self, identity, version, source):
        """Resolve a citation against current grants. Never read a historical copy."""
        source = clean(source, 64)
        context = self.snapshot(identity, version=number(version), for_model=True)
        for note in context["notes"]:
            if source == f"N{note['id']}":
                return {"id": source, "text": note["name"] + "\n" + note["body"]}
        for document in documents(context):
            if document["id"] == source:
                return document
        raise ValueError("This source is no longer available in the current chat.")

    def snapshot(self, identity, *, for_model=False, version=None):
        """Display keeps history. Inference sees only recent turns since the last scope change."""
        with self.transaction() as db:
            chat = self._chat(identity, version)
            chat["memory"] = bool(chat["memory"])
            chat["plan"] = json.loads(chat["plan"]) if chat["plan"] else None
            if for_model and chat["plan"] and chat["plan"].get("hidden"):
                chat["plan"] = {"hidden": True}
            columns = "id, name, body" if for_model else "id, name, length(body) AS size"
            chat["notes"] = [dict(r) for r in db.execute(
                f"SELECT {columns} FROM notes WHERE chat=? ORDER BY id", (identity,))]
            chat["memories"] = []
            if chat["memory"]:
                chat["memories"] = [dict(r) for r in db.execute(
                    "SELECT id, key, value, revision, updated FROM memories WHERE project=? ORDER BY id DESC",
                    (chat["project"],))]
            if for_model:
                rows = db.execute("""
                    SELECT prompt, answer FROM turns WHERE chat=? AND epoch=? ORDER BY id DESC LIMIT 6
                """, (identity, chat["epoch"]))
                chat["turns"] = list(reversed([dict(r) for r in rows]))
            else:
                chat["turns"] = []
                for row in db.execute("SELECT * FROM turns WHERE chat=? ORDER BY id", (identity,)):
                    turn = dict(row)
                    turn["report"] = json.loads(turn["report"])
                    turn["draft"] = json.loads(turn["draft"]) if turn["draft"] and chat["memory"] else None
                    chat["turns"].append(turn)
            return chat

    def finish(self, context, prompt, result):
        """Publish the answer and any staged checklist in the same transaction."""
        with self.transaction() as db:
            key = context["id"]
            chat = self._chat(key, context["version"])
            draft = json.dumps(result.draft) if result.draft and chat["memory"] else None
            db.execute("""INSERT INTO turns(chat, epoch, prompt, answer, model, report, draft, created)
                          VALUES(?,?,?,?,?,?,?,?)""",
                       (key, chat["epoch"], prompt, result.answer, result.model,
                        json.dumps(result.report), draft, now()))
            plan = json.dumps(result.plan) if result.plan else chat["plan"]
            db.execute("UPDATE chats SET plan=?, version=version+1, updated=? WHERE id=?", (plan, now(), key))

    def change(self, identity, version, action, fields):
        """Only the human interface can call these operations. Never register them as tools."""
        if not isinstance(fields, dict):
            raise ValueError("Expected fields.")
        number(version)
        with self.transaction() as db:
            chat = self._chat(identity, version)
            if action == "delete":
                db.execute("DELETE FROM chats WHERE id=?", (identity,))
                return
            reset = False
            if action == "access":
                enabled = flag(fields.get("memory"))
                if not enabled:
                    self._hide_plan(identity, chat["plan"])
                db.execute("UPDATE chats SET memory=? WHERE id=?", (enabled, identity))
                reset = True
            elif action == "attach":
                if db.execute("SELECT count(*) FROM notes WHERE chat=?", (identity,)).fetchone()[0] >= 8:
                    raise ValueError("Attach up to eight notes per chat.")
                db.execute("INSERT INTO notes(chat,name,body) VALUES(?,?,?)",
                           (identity, clean(fields.get("name"), 100), clean(fields.get("body"), 16000, True)))
            elif action == "detach":
                self._one(db.execute("DELETE FROM notes WHERE chat=? AND id=?",
                                     (identity, number(fields.get("id")))))
                self._hide_plan(identity, chat["plan"])
                reset = True
            elif action in ("save", "forget"):
                if not chat["memory"]:
                    raise ValueError("Project memory is off for this chat.")
                self._memory(chat, action, fields)
                if action == "forget" or "id" in fields:
                    for row in db.execute("SELECT id, plan FROM chats WHERE project=? AND memory=1",
                                          (chat["project"],)).fetchall():
                        self._hide_plan(row["id"], row["plan"])
                # Invalidate in-flight snapshots. Only corrections and deletions make
                # already retrieved facts stale. Keep unrelated drafts on new inserts.
                changed = action == "forget" or "id" in fields
                db.execute("""UPDATE chats SET epoch=epoch+?, version=version+1
                              WHERE project=? AND memory=1""", (int(changed), chat["project"]))
                if changed:
                    db.execute("UPDATE turns SET draft=NULL WHERE chat IN "
                               "(SELECT id FROM chats WHERE project=? AND memory=1)", (chat["project"],))
                elif "draft" in fields:
                    self._one(db.execute("UPDATE turns SET draft=NULL WHERE chat=? AND id=? AND draft IS NOT NULL",
                                         (identity, number(fields["draft"]))))
                else:
                    db.execute("UPDATE turns SET draft=NULL WHERE chat=? AND draft=?",
                               (identity, json.dumps({"key": fields.get("key"), "value": fields.get("value")})))
                return
            elif action == "edit_plan":
                plan = checklist(fields, json.loads(chat["plan"]) if chat["plan"] else None)
                db.execute("UPDATE chats SET plan=? WHERE id=?", (json.dumps(plan), identity))
                reset = True
            elif action in ("check", "clear_plan"):
                if not chat["plan"]:
                    raise ValueError("No current plan.")
                plan = json.loads(chat["plan"])
                if action == "check":
                    index = fields.get("index")
                    if type(index) is not int or not 0 <= index < len(plan["done"]):
                        raise ValueError("Unknown step.")
                    plan["done"][index] = flag(fields.get("done"))
                db.execute("UPDATE chats SET plan=? WHERE id=?",
                           (json.dumps(plan) if action == "check" else None, identity))
                reset = True
            elif action in ("rate", "dismiss"):
                turn = number(fields.get("id"))
                if action == "rate":
                    rating = fields.get("rating")
                    if type(rating) is not int or rating not in (-1, 0, 1):
                        raise ValueError("Choose a thumb or clear your rating.")
                    edit = db.execute("UPDATE turns SET rating=? WHERE chat=? AND id=?",
                                      (rating or None, identity, turn))
                else:
                    edit = db.execute("UPDATE turns SET draft=NULL WHERE chat=? AND id=?", (identity, turn))
                self._one(edit)
            else:
                raise ValueError("Unknown action.")
            if action in ("access", "detach"):
                db.execute("UPDATE turns SET draft=NULL WHERE chat=?", (identity,))
            db.execute("UPDATE chats SET version=version+1, epoch=epoch+?, updated=? WHERE id=?",
                       (int(reset), now(), identity))

    @staticmethod
    def _one(cursor):
        if cursor.rowcount != 1:
            raise Conflict("The item changed or is unavailable.")

    def _hide_plan(self, identity, plan):
        if plan:
            hidden = {**json.loads(plan), "hidden": True}
            self.db.execute("UPDATE chats SET plan=? WHERE id=?", (json.dumps(hidden), identity))

    def _memory(self, chat, action, fields):
        project = chat["project"]
        if action == "forget":
            self._one(self.db.execute("DELETE FROM memories WHERE project=? AND id=? AND revision=?",
                                      (project, number(fields.get("id")), number(fields.get("revision")))))
            return
        key, value = clean(fields.get("key"), 60), clean(fields.get("value"), 400)
        try:
            if "id" in fields:
                self._one(self.db.execute("""
                    UPDATE memories SET key=?, value=?, revision=revision+1, updated=?
                    WHERE project=? AND id=? AND revision=?
                """, (key, value, now(), project, number(fields["id"]), number(fields.get("revision")))))
            else:
                self.db.execute("INSERT INTO memories(project,key,value,revision,updated) VALUES(?,?,?,1,?)",
                                (project, key, value, now()))
        except sqlite3.IntegrityError:
            raise ValueError("That label already exists. Edit the saved memory to replace it.") from None
