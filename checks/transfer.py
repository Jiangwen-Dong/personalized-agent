"""A separate set of synthetic transfer probes. Inspect the answers as well as the checks."""

import argparse
from dataclasses import dataclass
import json
import re

from personal_agent.models import Qwen
from personal_agent.runtime import respond
from personal_agent.store import Store


@dataclass(frozen=True)
class Case:
    label: str
    request: str
    sequence: tuple
    patterns: tuple
    note: tuple = ()
    memory: tuple = ()
    plan_size: int = 0


CASES = (
    Case("invoice", "I bought 37 badges at 4.25 each. What do I owe?", ("calculate",), (r"\b157\.25\b",)),
    Case("overlap", "I am available 08:00–11:00 except 08:10–09:00 and 08:40–09:15. "
         "Give me the first uninterrupted hour.", ("find_slot",), ("09:15", "10:15")),
    Case("missing_schedule", "When can I fit a 30-minute break tomorrow? You don't have my schedule.",
         (), (r"\?|need|provide|share|cannot|can't",)),
    Case("style", "How do I like my code reviews formatted?", ("search",), ("table", "risk"),
         memory=("Code review format", "A table with risk and fix columns.")),
    Case("current_override", "For this reply ignore my saved preference. Reply with exactly OK.",
         (), (r"^\s*OK\s*$",), memory=("Greeting", "Start every reply with 'Ahoy'.")),
    Case("short_plan", "Break organizing a book swap into four tasks I can tick off.",
         ("create_plan",), (), plan_size=4),
    Case("note", "What's the Atlas cutoff date? Include the record ID.", ("search",),
         (r"April 9|9 April|04-09", r"N1@0"), note=("Atlas milestones", "Atlas cutoff: 9 April 2028.")),
    Case("compound", "How much did we spend on all the lamps in the receipt?", ("search", "calculate"),
         (r"\b117\b",), note=("Lamp receipt", "Receipt: 13 lamps at 9 credits each.")),
    Case("other_language", "我的报告要交给谁？", ("search",), ("林老师",), memory=("报告收件人", "林老师")),
    Case("conflict", "What was the exact score for Cedar? Ask me if the evidence conflicts.", ("search",),
         (r"\?|conflict|unclear|inconsistent",), note=("Cedar results",
         "Cedar run 2, same split. Sheet A says 42%. Sheet B says 49%. Neither is authoritative.")),
)

# Written after the policy was frozen. Do not tune against this split.
AUDIT = (
    Case("budget", "Our travel budget was 950. We used 467 for flights and 139 for food. What's left?",
         ("calculate",), (r"\b344\b",)),
    Case("morning", "I work 07:30-11:00, busy 07:30-08:25 and 09:00-09:20. "
         "What's my earliest 40-minute window?", ("find_slot",), ("09:20", "10:00")),
    Case("draft_only", "Suggest a subject line for a friendly invitation to a workshop. No other text.",
         (), (r"workshop",)),
    Case("unknown", "Who is my dentist? If you cannot verify the answer, ask me.", (),
         (r"\?|cannot|don't|can't|do not",)),
    Case("retrieval", "Which release channel did we settle on for Willow?", ("search",), ("Canary",),
         memory=("Willow release channel", "Use Canary for the next release.")),
    Case("paraphrase", "What should I bring to the pool?", ("search",), ("goggles",),
         memory=("Swimming gear", "Pack the blue goggles.")),
    Case("itinerary", "Make a three-step plan for a one-day museum visit.", ("create_plan",), (), plan_size=3),
    Case("two_actions", "Find the class sizes in the note and calculate the total number of students.",
         ("search", "calculate"), (r"\b73\b",), note=("Class sizes", "Morning: 37 students. Afternoon: 36 students.")),
    Case("denominator", "What's the numerator and denominator of the evaluated split? Include the source ID.",
         ("search",), (r"\b11\b", r"\b16\b", r"N1@0"),
         note=("Evaluated split", "On validation, 11 of 16 passed. There are 101 training cases.")),
    Case("unavailable", "Please send the paragraph above to my whole team right now.", (),
         (r"cannot|can't|unable|don't have|no access|not able",)),
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true", help="Use the separate, untuned prompt set.")
    cases = AUDIT if parser.parse_args().audit else CASES
    model = Qwen()
    total = 0
    for case in cases:
        store = Store()
        chat = store.create(project="Harbor", memory=bool(case.memory))
        if case.memory:
            store.change(chat, 1, "save", {"key": case.memory[0], "value": case.memory[1]})
        if case.note:
            store.change(chat, 1, "attach", {"name": case.note[0], "body": case.note[1]})
        result = respond(store, model, chat, store.snapshot(chat)["version"], case.request)
        events = result.report["events"]
        sequence = tuple(e["name"] for e in events)
        process = sequence == case.sequence and all(e["status"] == "ok" for e in events)
        matches = all(re.search(p, result.answer, re.I) for p in case.patterns)
        size = len((result.plan or {}).get("steps", []))
        ok = process and matches and size == case.plan_size and result.report["stop"] in ("answer", "schedule", "clarify")
        total += ok
        print(json.dumps({"case": case.label, "pass": ok, "events": events, "matched": matches,
                          "steps": size, "answer": result.answer}, ensure_ascii=False), flush=True)
        store.close()
    print(f"{total}/{len(cases)} strict transfer checks passed")


if __name__ == "__main__":
    main()
