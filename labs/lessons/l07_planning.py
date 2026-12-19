"""An observation-driven policy and a fixed workflow share tools and a verifier."""

import json

from personal_agent.models import Generation, proposal
from personal_agent.runtime import respond
from personal_agent.store import Store


class ReportPolicy:
    name = "fixture policy"

    def __init__(self, adaptive):
        self.adaptive = adaptive

    def generate(self, messages, tools, cancel):
        observations = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        supplied = "18 of 24" in messages[1]["content"]
        if not observations and (not self.adaptive or not supplied):
            return proposal("search", query="pilot")
        sources = observations[0].get("sources", []) if observations else []
        if not supplied and not sources and self.adaptive:
            return Generation("What are the verified pilot counts?")
        if not observations or "result" not in observations[-1]:
            if not supplied and sources:
                evidence = sources[0]["text"].split()
                a, b = evidence[-3], evidence[-1]
            else:
                a, b = "18", "24"
            return proposal("calculate", expression=f"{a}/{b}*100")
        return Generation(observations[-1]["result"] + "%")


def critical_path(jobs):
    """Topological scheduling with unlimited workers and known job durations."""
    finish = {}
    while len(finish) < len(jobs):
        ready = [key for key, (_, deps) in jobs.items() if key not in finish and set(deps) <= finish.keys()]
        if not ready:
            raise ValueError("Unresolved dependency or cycle.")
        for key in ready:
            duration, deps = jobs[key]
            finish[key] = duration + max((finish[d] for d in deps), default=0)
    return max(finish.values(), default=0)


def experiment():
    rows = []
    for mode in ("fixed", "adaptive"):
        for kind, question, body in (
            ("complete", "Report the percentage for 18 of 24.", "Unrelated"),
            ("lookup", "Report the pilot percentage.", "Pilot 7 of 8"),
            ("missing", "Report the pilot percentage.", "Unrelated"),
        ):
            s = Store()
            try:
                chat = s.create()
                s.change(chat, 1, "attach", {"name": "Results", "body": body})
                result = respond(s, ReportPolicy(mode == "adaptive"), chat, 2, question)
                # The oracle comes from the case specification, never the calculator output.
                expected = {"complete": "75.00%", "lookup": "87.500%", "missing": "?"}[kind]
                ok = result.answer.endswith("?") if expected == "?" else float(result.answer[:-1]) == float(expected[:-1])
                rows.append({"policy": mode, "case": kind, "answer": result.answer, "correct": ok,
                             "calls": [e["name"] for e in result.report["events"]],
                             "decisions": result.report["decisions"], "tokens": result.report["input_tokens"]})
            finally:
                s.close()
    jobs = {"read A": (4, []), "read B": (7, []), "compare": (3, ["read A", "read B"]),
            "verify": (2, ["compare"])}
    return {"runs": rows, "sequential_ticks": sum(d for d, _ in jobs.values()),
            "parallel_ticks": critical_path(jobs)}


def check(data):
    runs = data["runs"]
    if [r["correct"] for r in runs] != [True, True, False, True, True, True]:
        raise AssertionError("Check behavior for missing evidence.")
    if runs[3]["calls"] != ["calculate"] or runs[4]["calls"] != ["search", "calculate"]:
        raise AssertionError("Decide again after observing the evidence.")
    if data["parallel_ticks"] != 12 or data["sequential_ticks"] != 16:
        raise AssertionError("Respect both dependencies.")
