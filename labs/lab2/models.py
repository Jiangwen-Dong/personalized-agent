"""Offline model stand-ins and helpers for the lab's common message format."""

import json

from .loop import DAY


REQUEST = f"Suggest 45 uninterrupted minutes for a report on {DAY}, 09:00–12:00 UTC."
CASES = {
    "lookup": (REQUEST, DAY),
    "direct": (REQUEST + " My only free window is 10:00–10:45 UTC.", DAY),
    "ask": (REQUEST + " I have not shared my availability.", None),
    "no-fit": (REQUEST.replace("45", "90"), DAY),
    "repair": (REQUEST, DAY),
    "denied": (REQUEST, DAY),
    "loop": (REQUEST, DAY),
}


def text(content):
    return {"role": "assistant", "content": content}


def proposal(call_id, name, arguments):
    return {"role": "assistant", "tool_calls": [{
        "type": "function", "id": call_id,
        "function": {"name": name, "arguments": arguments},
    }]}


def replay(case):
    """Script model decisions. The harness computes observations on each run."""
    def respond(messages, tools):
        if case == "direct":
            return text("Use your stated window of 10:00–10:45 UTC.")
        if not tools:
            return text("Which times are free that morning?")
        previous = [m for m in messages if m["role"] == "tool"]
        if previous and case != "loop":
            result = json.loads(previous[-1]["content"])
            if result["status"] == "ok":
                return text(f"Try {result['start']}–{result['end']} UTC. Nothing was booked.")
            if result["status"] == "no_fit":
                return text("No uninterrupted slot fits. Could the time window change?")
            if result["status"] != "invalid_arguments":
                return text("I couldn't confirm a slot. Which times are free?")
        args = {"day": DAY, "minutes": 90 if case == "no-fit" else 45}
        if case == "denied":
            args["day"] = "2027-03-05"
        if case == "repair" and not previous:
            args["minutes"] = "45"
        return proposal(f"c{len(previous) + 1}", "find_slot", json.dumps(args))

    return respond


def play(messages, tools):
    """Let the learner choose the next action without running model inference."""
    if messages[-1]["role"] == "user":
        print(messages[0]["content"])
        print(messages[-1]["content"])
        print("Offered tools", json.dumps(tools, indent=2))
        print("Enter /call NAME JSON or type your final answer. Use /quit to stop.")
    else:
        print("Observation", messages[-1]["tool_call_id"], messages[-1]["content"])
    while True:
        line = input("Assistant > ").strip()
        if line == "/quit":
            raise EOFError
        if line.startswith("/call "):
            parts = line.split(maxsplit=2)
            if len(parts) == 3:
                return proposal(f"c{len(messages) // 2}", parts[1], parts[2])
        elif line and line != "/call":
            return text(line)
        print("Use /call NAME JSON or type an answer.")
