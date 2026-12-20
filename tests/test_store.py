from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from personal_agent.models import Guide
from personal_agent.runtime import respond
from personal_agent.store import Conflict, Store
from personal_agent.tools import Toolbox, documents


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.s = Store()
        self.addCleanup(self.s.close)
        self.a = self.s.create("A", memory=True)
        self.b = self.s.create("A", memory=True)
        self.off = self.s.create("A")
        self.c = self.s.create("B", memory=True)

    def change(self, who, operation, **fields):
        self.s.change(who, self.s.snapshot(who)["version"], operation, fields)

    def ask(self, who, text):
        return respond(self.s, Guide(), who, self.s.snapshot(who)["version"], text)

    def model(self, who):
        return self.s.snapshot(who, for_model=True)

    def test_draft_requires_an_enabled_project_and_human_write(self):
        self.assertFalse(self.ask(self.off, "Remember code = juniper").draft)
        draft = self.ask(self.a, "Remember code = juniper").draft
        self.assertEqual(self.model(self.b)["memories"], [])
        self.change(self.a, "save", **draft)
        self.assertIn("juniper", self.ask(self.b, "Search code").answer)
        for chat in (self.off, self.c):
            self.assertFalse(list(documents(self.model(chat))))
        self.assertFalse(self.s.snapshot(self.a)["turns"][0]["draft"])
        with self.assertRaises(ValueError):
            self.change(self.off, "save", **draft)

    def test_correction_clears_derived_context_and_forget_reaches_sibling(self):
        self.change(self.a, "save", key="deadline", value="Tuesday")
        self.assertIn("Tuesday", self.ask(self.b, "Search deadline").answer)
        before = self.model(self.b)
        memory = before["memories"][0]
        self.change(self.a, "save", id=memory["id"], revision=1, key="deadline", value="Friday")
        self.assertNotIn("Tuesday", str(self.model(self.b)))
        self.assertIn("Tuesday", str(self.s.snapshot(self.b)))
        self.assertIn("Friday", self.ask(self.b, "Search deadline").answer)
        with self.assertRaises(Conflict):
            self.change(self.a, "forget", id=memory["id"], revision=1)
        with self.assertRaises(Conflict):
            self.s.change(self.b, before["version"], "save", {"key": "new", "value": "stale"})
        with self.assertRaises(Conflict):
            self.change(self.c, "forget", id=memory["id"], revision=2)
        self.change(self.a, "forget", id=memory["id"], revision=2)
        self.assertNotIn("Friday", str(self.model(self.b)))
        self.assertEqual(list(documents(self.model(self.a))), [])

    def test_removal_hides_derived_plan_notes_and_history(self):
        self.change(self.a, "attach", name="Note", body="private fact")
        self.assertNotIn("private fact", str(self.s.snapshot(self.a)))
        self.assertIn("private fact", self.ask(self.a, "Search fact").answer)
        self.assertNotIn("private fact", self.ask(self.b, "Search fact").answer)
        self.ask(self.a, "Plan private fact")
        self.change(self.a, "detach", id=self.model(self.a)["notes"][0]["id"])
        current = self.model(self.a)
        self.assertNotIn("private fact", str(current))
        self.assertNotIn("read_plan", Toolbox(current).allowed())
        self.assertTrue(self.s.snapshot(self.a)["plan"]["hidden"])

    def test_citation_inspection_requires_both_current_scope_and_revision(self):
        self.change(self.a, "save", key="color", value="blue")
        old = self.model(self.a)
        item = old["memories"][0]
        citation = f"M{item['id']}.v1"
        self.assertIn("blue", self.s.inspect(self.a, old["version"], citation)["text"])
        self.change(self.b, "save", id=item["id"], revision=1, key="color", value="red")
        with self.assertRaises(Conflict):
            self.s.inspect(self.a, old["version"], citation)
        with self.assertRaises(ValueError):
            self.s.inspect(self.a, self.model(self.a)["version"], citation)
        self.change(self.a, "attach", name="doc", body="a" * 500 + "suffix")
        ctx = self.model(self.a)
        note = f"N{ctx['notes'][0]['id']}"
        self.assertIn("suffix", self.s.inspect(self.a, ctx["version"], note + "@440")["text"])
        self.assertNotIn("suffix", self.s.inspect(self.a, ctx["version"], note + "@0")["text"])
        for who in (self.b, self.off, self.c):
            with self.assertRaises(ValueError):
                self.s.inspect(who, self.model(who)["version"], note)

    def test_plan_edit_preserves_only_unchanged_checked_steps_and_hidden_state(self):
        self.change(self.a, "edit_plan", title="Talk", steps=["Prepare", "Present"])
        self.change(self.a, "check", index=0, done=True)
        self.change(self.a, "edit_plan", title="Talk", steps=["Review", "Prepare", "Deliver"])
        self.assertEqual(self.model(self.a)["plan"]["done"], [False, True, False])
        with self.assertRaises(ValueError):
            self.change(self.a, "edit_plan", title="Talk", steps=["Write", "write "])
        self.change(self.a, "access", memory=False)
        self.change(self.a, "edit_plan", title="Talk", steps=["Write", "Deliver"])
        self.assertEqual(self.model(self.a)["plan"], {"hidden": True})
        self.assertEqual(self.s.snapshot(self.a)["plan"]["done"], [False, False])

    def test_revocation_invalidates_drafts_and_upcoming_actions(self):
        self.change(self.a, "save", key="color", value="blue")
        self.ask(self.a, "Search color")
        self.ask(self.a, "Remember code = juniper")
        self.change(self.a, "access", memory=False)
        self.assertNotIn("blue", str(self.model(self.a)))
        self.assertNotIn("search", Toolbox(self.model(self.a)).allowed())
        self.change(self.a, "access", memory=True)
        self.assertFalse(any(t["draft"] for t in self.s.snapshot(self.a)["turns"]))
        self.assertEqual(self.model(self.a)["turns"], [])
        self.assertIn("blue", self.ask(self.a, "Search color").answer)

    def test_cross_chat_ids_and_untyped_fields_rejected(self):
        self.change(self.a, "attach", name="note", body="fact")
        self.ask(self.a, "Search fact")
        for operation, fields in [
            ("detach", {"id": self.model(self.a)["notes"][0]["id"]}),
            ("rate", {"id": self.s.snapshot(self.a)["turns"][0]["id"], "rating": 1}),
            ("access", {"memory": "false"}), ("attach", {"name": "name", "body": "x" * 16001}),
            ("save", {"key": "", "value": "text"}), ("forget", {"id": True, "revision": 1}),
        ]:
            with self.assertRaises(ValueError):
                self.change(self.b, operation, **fields)
        self.assertEqual(self.s.snapshot(self.b)["version"], 1)

    def test_confirmation_collision_and_duplicate_commit(self):
        self.change(self.a, "save", key="Code", value="first")
        old = self.model(self.a)
        with self.assertRaises(ValueError):
            self.change(self.a, "save", key="CODE", value="second")
        turn = self.ask(self.a, "Plan a pilot")
        with self.assertRaises(Conflict):
            self.s.finish(old, "Plan a pilot", turn)
        self.assertEqual(len(self.model(self.a)["turns"]), 1)
        self.assertEqual(self.model(self.a)["memories"][0]["value"], "first")

    def test_delete_chat_cascades_but_preserves_separately_approved_fact(self):
        self.change(self.a, "save", key="code", value="a")
        self.change(self.a, "attach", name="test", body="data")
        self.ask(self.a, "Calculate 42")
        self.change(self.a, "delete")
        for table in ["notes", "turns"]:
            self.assertEqual(self.s.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
        self.assertEqual(len(self.model(self.b)["memories"]), 1)
        with self.assertRaises(ValueError):
            self.model(self.a)

    def test_reopen_and_future_schema_protection(self):
        with TemporaryDirectory() as root:
            s = Store(root)
            chat = s.create(memory=True)
            s.change(chat, 1, "save", {"key": "k", "value": "v"})
            s.close()
            s = Store(root)
            self.assertEqual(s.snapshot(chat)["memories"][0]["value"], "v")
            s.close()
            db = sqlite3.connect(Path(root) / "agent.sqlite3")
            db.execute("PRAGMA user_version=999")
            db.close()
            with self.assertRaises(ValueError):
                Store(root)
