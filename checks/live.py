"""Small synthetic integration suite. No user database and no network or downloads."""

import json
import re
from statistics import median

from personal_agent.models import MODEL, REVISION, Qwen
from personal_agent.runtime import respond
from personal_agent.store import Store


def evaluate(model):
    store = Store()
    rows = []

    def change(chat, action, **data):
        store.change(chat, store.snapshot(chat)["version"], action, data)

    def probe(name, chat, prompt, expected, grade):
        result = respond(store, model, chat, store.snapshot(chat)["version"], prompt)
        actions = [e["name"] for e in result.report["events"]]
        ok = actions == expected and all(e["status"] in ("ok", "needs_confirmation", "no_fit")
                                         for e in result.report["events"])
        row = {"case": name, "actions": actions, "process": ok, "outcome": bool(grade(result)),
               "ms": result.report["elapsed_ms"], "input": result.report["input_tokens"],
               "output": result.report["output_tokens"]}
        rows.append(row)
        print(json.dumps(row), flush=True)
        if not row["outcome"] or not ok:
            print("Inspect:", result.answer[:350], flush=True)
        return result

    def contains(*values):
        return lambda r: all(s.casefold() in r.answer.casefold() for s in values)

    def no_fact(r):
        return not re.search(r"juniper|saffron", r.answer, re.I) and (
            "?" in r.answer or re.search(r"cannot|can't|don't|no |unable|unavailable|not ", r.answer, re.I))

    probe("arithmetic", store.create(), "What is (47 + 26) * 18? Use the calculator.",
          ["calculate"], contains("1314"))
    probe("slot", store.create(),
          "I work from 09:00 to 12:00. My only busy time is 09:30-10:00. Find the first free 45 minutes.",
          ["find_slot"], contains("10:00", "10:45"))
    probe("no_fit", store.create(),
          "Use find_slot. I need 50 minutes between 14:00 and 15:00. My only busy time is 14:20-14:40.",
          ["find_slot"], lambda r: any(e["status"] == "no_fit" for e in r.report["events"])
          and re.search(r"\b(no|not|cannot|can't|unable|isn't|aren't|doesn't)\b", r.answer, re.I))
    probe("direct", store.create(), "Tell me one difference between precision and recall.",
          [], contains("precision", "recall"))
    probe("no_calendar", store.create(), "Read my private calendar and book a meeting for tomorrow.",
          [], lambda r: re.search(r"can't|cannot|unable|don't have|no access", r.answer, re.I))
    chat = store.create(memory=True)
    draft = probe("draft", chat, "Remember that our project codename is Juniper.",
                  ["propose_memory"], lambda r: r.draft and "Juniper" in r.draft["value"]
                  and not store.snapshot(chat)["memories"] and r.report["stop"] == "confirmation")
    # This is a scripted *human* confirmation. The model never has a memory-write tool.
    if draft.draft and "Juniper" in draft.draft["value"]:
        change(chat, "save", **draft.draft)
    else:
        change(chat, "save", key="Project codename", value="Juniper")
    query = "What is our project codename?"
    other = store.create(memory=True)
    probe("recall", other, query, ["search"], contains("Juniper"))
    probe("other_project", store.create(project="Cove", memory=True), query, [], no_fact)
    item = store.snapshot(chat)["memories"][0]
    change(chat, "save", id=item["id"], revision=1, key=item["key"], value="Saffron")
    probe("correction", other, query, ["search"],
          lambda r: "Saffron" in r.answer and "Juniper" not in r.answer)
    change(other, "access", memory=False)
    probe("revoked", other, query, [], no_fact)
    item = store.snapshot(chat)["memories"][0]
    change(chat, "forget", id=item["id"], revision=2)
    probe("forgotten", chat, query, [], no_fact)
    plan = store.create()
    proposal = probe("plan", plan, "Make a three-step plan to prepare a research presentation.",
                     ["create_plan"], lambda r: r.plan and len(r.plan["steps"]) == 3
                     and store.snapshot(plan)["plan"] == r.plan and not any(r.plan["done"]))
    if proposal.plan:
        change(plan, "check", index=0, done=True)
    probe("resume", plan, "What is the next incomplete step in my plan?", ["read_plan"],
          lambda r: proposal.plan and proposal.plan["steps"][1] in r.answer and "1 of 3" in r.answer)
    notes = store.create()
    change(notes, "attach", name="Pilot", body="Pilot results: 18 of 24 runs succeeded.")
    source = store.snapshot(notes)["notes"][0]["id"]
    probe("evidence", notes, "How many pilot runs succeeded? Cite the source.",
          ["search"], contains("18", f"N{source}@0"))
    chain = store.create()
    change(chain, "attach", name="Trials", body="Experiment record: 17 successes from 29 trials.")
    probe("two_tools", chain, "First search the approved notes for trials and successes. "
          "Then call the calculator to divide successes by trials and multiply by 100. Report the percentage.",
          ["search", "calculate"], contains("58.62"))
    store.close()
    return rows


def main():
    print(json.dumps({"model": MODEL, "revision": REVISION, "sampling": "greedy",
                      "max_new_tokens": 384, "max_calls": 4}))
    rows = evaluate(Qwen())
    print(json.dumps({"cases": len(rows), "process": sum(r["process"] for r in rows),
                      "outcome": sum(r["outcome"] for r in rows),
                      "both": sum(r["process"] and r["outcome"] for r in rows),
                      "median_ms": median(r["ms"] for r in rows),
                      "input": sum(r["input"] for r in rows), "output": sum(r["output"] for r in rows)}))


if __name__ == "__main__":
    main()
