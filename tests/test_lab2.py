"""Lab 2 uses fictional data and no network, including the live adapter tests."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock

from labs.lab2.loop import DAY, TOOL, find_slot, run
from labs.lab2.models import CASES, REQUEST, proposal, replay, text
from labs.lab2.qwen import parse_reply, template_messages


def call(call_id="c1", **args):
    values = {"day": DAY, "minutes": 45, **args}
    return proposal(call_id, "find_slot", json.dumps(values))


def observations(result):
    return [json.loads(m["content"]) for m in result.messages if m["role"] == "tool"]


class LoopTest(unittest.TestCase):
    def test_replay_paths_count_executions_independently(self):
        cases = {
            "lookup": (["ok"], 1),
            "direct": ([], 0),
            "ask": ([], 0),
            "no-fit": (["no_fit"], 1),
            "repair": (["invalid_arguments", "ok"], 1),
            "denied": (["denied"], 0),
            "loop": (["ok", "ok"], 2),
        }
        self.assertEqual(set(cases), set(CASES))
        for case, (statuses, count) in cases.items():
            with self.subTest(case=case):
                request, grant = CASES[case]
                lookup = Mock(wraps=find_slot)
                result = run(replay(case), request, allowed_day=grant, lookup=lookup)
                self.assertEqual([r["status"] for r in observations(result)], statuses)
                self.assertEqual(lookup.call_count, count)
                self.assertEqual(result.stop, "budget" if case == "loop" else "answer")

    def test_next_turn_receives_the_actual_result_and_matching_call_id(self):
        model = Mock(wraps=replay("lookup"))
        lookup = Mock(return_value={"status": "ok", "start": "09:15", "end": "10:00"})
        result = run(model, REQUEST, allowed_day=DAY, lookup=lookup)
        lookup.assert_called_once_with(day=DAY, minutes=45)
        first, second = model.call_args_list
        self.assertEqual(first.args[1], [TOOL])
        self.assertEqual(len(first.args[0]), 2)
        messages = second.args[0]
        self.assertEqual([m["role"] for m in messages], ["developer", "user", "assistant", "tool"])
        self.assertEqual(messages[2]["tool_calls"][0]["id"], messages[3]["tool_call_id"])
        self.assertIn("09:15–10:00", result.messages[-1]["content"])

    def test_plain_json_text_never_dispatches(self):
        lookup = Mock()
        result = run(Mock(return_value=text(json.dumps(call()))), REQUEST, allowed_day=DAY, lookup=lookup)
        self.assertEqual(result.stop, "answer")
        lookup.assert_not_called()

    def test_invalid_or_unapproved_calls_never_dispatch(self):
        for grant, message, reason in (
            (None, call(), "denied"),
            (DAY, call(day="2027-03-05"), "denied"),
            (DAY, proposal("c1", "create_event", "{}"), "denied"),
            (DAY, call(approved=True), "invalid_arguments"),
            (DAY, call(minutes=True), "invalid_arguments"),
            (DAY, call(minutes=0), "invalid_arguments"),
            (DAY, call(minutes=181), "invalid_arguments"),
            (DAY, proposal("c1", "find_slot", "{"), "invalid_arguments"),
            (DAY, proposal("c1", "find_slot", "[]"), "invalid_arguments"),
            (DAY, proposal("c1", "find_slot", '{"day":"2027-03-04","minutes":5,"minutes":45}'),
             "invalid_arguments"),
        ):
            with self.subTest(message=message, grant=grant):
                lookup = Mock()
                model = Mock(side_effect=[message, text("Please clarify.")])
                result = run(model, REQUEST, allowed_day=grant, lookup=lookup)
                self.assertEqual(observations(result), [{"status": reason}])
                self.assertEqual(model.call_args_list[0].args[1], [TOOL] if grant else [])
                lookup.assert_not_called()

    def test_incomplete_parallel_and_replayed_calls_stop(self):
        parallel = call()
        parallel["tool_calls"] += call("c2")["tool_calls"]
        for message in (None, {}, text(""), call(""), parallel, {"role": "assistant", "tool_calls": [{}]}):
            lookup = Mock()
            result = run(Mock(return_value=message), REQUEST, allowed_day=DAY, lookup=lookup)
            self.assertEqual(result.stop, "invalid_message")
            lookup.assert_not_called()
        lookup = Mock(wraps=find_slot)
        result = run(Mock(return_value=call()), REQUEST, allowed_day=DAY, lookup=lookup)
        self.assertEqual(result.stop, "invalid_message")
        lookup.assert_called_once()

    def test_denied_attempts_consume_budget_even_with_new_ids(self):
        model = Mock(side_effect=[call("c1"), call("c2")])
        lookup = Mock()
        result = run(model, REQUEST, max_calls=1, lookup=lookup)
        self.assertEqual(result.stop, "budget")
        self.assertEqual(observations(result), [{"status": "denied"}])
        self.assertEqual(model.call_count, 2)
        lookup.assert_not_called()


class AdapterTest(unittest.TestCase):
    def test_recorded_gpu_generations_reproduce_the_lookup_trace_offline(self):
        path = Path(__file__).resolve().parents[1] / "labs/lab2/lookup.trace.json"
        trace = json.loads(path.read_text(encoding="utf-8"))
        replies = [parse_reply(g["raw"], f"c{i}") for i, g in enumerate(trace["generations"], 1)]
        result = run(Mock(side_effect=replies), REQUEST, allowed_day=DAY)
        self.assertEqual(trace["tools"], [TOOL])
        self.assertEqual(result.stop, trace["stop"])
        self.assertEqual(result.messages, trace["messages"])

    def test_qwen_round_trip_preserves_argument_types(self):
        body = '{"name":"find_slot","arguments":{"day":"2027-03-04","minutes":45}}'
        message = parse_reply(f"<tool_call>\n{body}\n</tool_call>", "c1")
        self.assertEqual(message, call())
        self.assertEqual(parse_reply(body, "c1"), text(body))
        result = run(Mock(side_effect=[message, text("Done")]), REQUEST, allowed_day=DAY)
        history = template_messages(result.messages)
        self.assertEqual(history[0]["role"], "system")
        self.assertEqual(history[2]["tool_calls"][0]["function"], json.loads(body))
        self.assertEqual(history[3]["tool_call_id"], "c1")
        self.assertEqual(result.messages[0]["role"], "developer")
        self.assertEqual(result.messages[2], message)

    def test_qwen_rejects_partial_multiple_and_ambiguous_calls(self):
        tagged = '<tool_call>{"name":"find_slot","arguments":{}}</tool_call>'
        for raw in (
            tagged + tagged, tagged[:-2], "prose " + tagged, "<tool_call>{</tool_call>",
            '<tool_call>{"name":"a","name":"b","arguments":{}}</tool_call>',
        ):
            self.assertIsNone(parse_reply(raw, "c1"))


class CommandTest(unittest.TestCase):
    def cli(self, *args, lines=""):
        return subprocess.run(
            [sys.executable, "-B", "-m", "labs.lab2", *args],
            cwd=Path(__file__).resolve().parents[1], env={"PYTHONUTF8": "1"},
            input=lines, capture_output=True, text=True, timeout=10,
        )

    def test_transcript_and_play(self):
        result = self.cli("--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        trace = json.loads(result.stdout)
        self.assertEqual(trace["source"], "scripted")
        self.assertEqual(trace["messages"][-2]["role"], "tool")
        played = self.cli("--play", lines='/call find_slot {"day":"2027-03-04","minutes":45}\nDone\n')
        self.assertEqual(played.returncode, 0, played.stderr)
        self.assertIn("Observation c1", played.stdout)
        self.assertIn("10:45", played.stdout)
        self.assertEqual(self.cli("loop").returncode, 1)

    def test_rejects_incompatible_options_before_loading_weights(self):
        self.assertEqual(self.cli("--play", "--qwen").returncode, 2)
        self.assertEqual(self.cli("denied", "--qwen").returncode, 2)
