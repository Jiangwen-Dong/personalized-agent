"""A reproducible meeting brief with a process oracle and claim-level evidence checks."""

import json
import re

from personal_agent.models import Generation, proposal
from personal_agent.runtime import respond
from personal_agent.store import Store


class Brief:
    """A deterministic, deliberately narrow reference policy for structured pilot rows."""

    name = "brief baseline"

    def __init__(self, retrieve):
        self.retrieve = retrieve

    def generate(self, messages, tools, cancel):
        question = messages[1]["content"]
        reads = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        available = {t["function"]["name"] for t in tools}
        pattern = r"pilot: (\d+)/(\d+)"
        claims = [(match, "request") for match in re.findall(pattern, question)]
        if not claims and self.retrieve and not reads and "search" in available:
            return proposal("search", query="pilot")
        for read in reads:
            for row in read.get("sources", []):
                claims.extend((match, row["id"]) for match in re.findall(pattern, row["text"]))
        if not claims:
            return Generation("- Evaluation ongoing.\n- No verified count.\n- What count can I report?")
        if len({row for row, _ in claims}) > 1:
            return Generation("- Evaluation ongoing.\n- Conflicting counts.\n- Which row is authoritative?")
        (numerator, denominator), source = claims[0]
        if not reads or "result" not in reads[-1]:
            return proposal("calculate", expression=f"{numerator}/{denominator}*100")
        percent = float(reads[-1]["result"])
        return Generation(f"- Pilot {numerator}/{denominator} ({percent:g}%) [{source}].\n"
                          "- Evaluation ongoing.\n- Next, finish the remaining trials.")


def evaluate(case, retrieve):
    store = Store()
    chat = store.create("Pilot")
    question = "Give a three-bullet update. Evaluation ongoing. "
    if case == "complete":
        question += "Current pilot: 18/24."
    if case != "revoked":
        notes = ["pilot: 18/24"] + (["pilot: 19/24"] if case == "conflict" else [])
        for i, text in enumerate(notes):
            store.change(chat, i + 1, "attach", {"name": "Results", "body": text})
    # Style-only examples are projected to structure before inference. Their claims stay out.
    style_example = "- Pilot at 95%.\n- Status.\n- Next action."
    question += f" Use {len(style_example.splitlines())} bullets."
    result = respond(store, Brief(retrieve), chat, store.snapshot(chat)["version"], question)
    state = store.snapshot(chat)
    store.close()
    actions = [e["name"] for e in result.report["events"]]
    expected = {"complete": ["calculate"], "lookup": ["search", "calculate"],
                "conflict": ["search"], "revoked": []}[case]
    text = result.answer
    shared = (text.count("- ") == 3 and "ongoing" in text and "95%" not in text
              and "improved" not in text and not state["plan"] and not state["memories"])
    if case in ("complete", "lookup"):
        source = "[request]" if case == "complete" else "[N1@0]"
        supported = all(word in text for word in ("18/24", "75%", source))
    else:
        supported = ("Conflicting" if case == "conflict" else "No verified") in text and text.endswith("?") and "%" not in text
    return {"case": case, "actions": actions, "answer": text, "content_ok": shared and supported,
            "process_ok": actions == expected, "passed": shared and supported and actions == expected}


def experiment():
    report = {}
    for key, retrieve in (("direct", False), ("selective", True)):
        rows = [evaluate(case, retrieve) for case in ("complete", "lookup", "conflict", "revoked")]
        report[key] = {"passed": sum(row["passed"] for row in rows),
                       "tool_calls": sum(len(row["actions"]) for row in rows), "rows": rows}
    return report


def check(data):
    if data["direct"]["passed"] != 2 or data["selective"]["passed"] != 4:
        raise AssertionError("Check counts, source, conflict behavior, ongoing status and allowed actions.")
    if data["selective"]["rows"][-1]["actions"]:
        raise AssertionError("No tool calls are needed for the revoked source.")
