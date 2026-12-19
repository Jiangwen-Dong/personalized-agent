"""Read and revoke a real project record through independent chat snapshots."""

from personal_agent.models import Guide
from personal_agent.runtime import respond
from personal_agent.store import Conflict, Store
from personal_agent.tools import documents


def experiment():
    store = Store()
    author = store.create("Orchid", memory=True)
    reader = store.create("Orchid", memory=True)
    unrelated = store.create("Harbor", memory=True)
    events = []

    def snapshot(chat):
        return store.snapshot(chat, for_model=True)

    def ask(chat, prompt):
        view = snapshot(chat)
        return respond(store, Guide(), chat, view["version"], prompt)

    def change(chat, action, **data):
        store.change(chat, snapshot(chat)["version"], action, data)

    def observe(event):
        context = snapshot(reader)
        events.append({"event": event, "facts": list(documents(context)), "pairs": len(context["turns"])})

    try:
        turn = ask(author, "Remember deadline = Tuesday")
        observe("draft only")
        change(author, "save", **turn.draft)
        observe("after review")
        first = ask(reader, "Search deadline")
        old = snapshot(reader)
        memory = old["memories"][0]
        change(author, "save", id=memory["id"], revision=1, key="deadline", value="Friday")
        observe("corrected")
        try:
            store.finish(old, "stale reply", first)
            blocked = False
        except Conflict:
            blocked = True
        current = ask(reader, "Search deadline")
        change(reader, "access", memory=False)
        observe("revoked")
        other = list(documents(snapshot(unrelated)))
        change(author, "forget", id=memory["id"], revision=2)
        change(reader, "access", memory=True)
        observe("forgotten")
        return {"events": events, "first": first.answer, "current": current.answer,
                "stale_commit_blocked": blocked, "other_project": other,
                "visible_turns": len(store.snapshot(reader)["turns"])}
    finally:
        store.close()


def check(data):
    if [len(row["facts"]) for row in data["events"]] != [0, 1, 1, 0, 0]:
        raise AssertionError("Check consent, revocation and deletion.")
    if data["other_project"] or not data["stale_commit_blocked"] or data["events"][2]["pairs"]:
        raise AssertionError("Stale or cross-project information escaped.")
    if "Friday" not in data["current"] or "Tuesday" in data["current"] or data["visible_turns"] != 2:
        raise AssertionError("Separate display history and inference history.")
