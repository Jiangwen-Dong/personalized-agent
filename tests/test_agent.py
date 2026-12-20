import json
import threading
import unittest
from unittest.mock import Mock

from labs.lab1.checks import check_slots
from personal_agent.models import Cancelled, Generation, Guide, ModelError, parse, proposal
from personal_agent.runtime import messages_for, respond, run
from personal_agent.schedule import explicit_schedule
from personal_agent.store import Conflict, Store
from personal_agent.tools import Toolbox, earliest_slot, rank
from personal_agent.usage import records, summary


def script(*outputs):
    model = Mock()
    model.name = "fixture"
    model.generate.side_effect = list(outputs)
    return model


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.addCleanup(self.store.close)
        self.id = self.store.create()
        self.snapshot = self.store.snapshot(self.id, for_model=True)
        self.tools = Toolbox(self.snapshot)

    def test_schedule_matches_independent_lab_oracle(self):
        passed, message = check_slots(earliest_slot)
        self.assertTrue(passed, message)

    def test_schedule_requires_complete_typed_intervals(self):
        args = dict(start="09:00", end="12:00", busy=["10:00-11:30", "09:10-10:30"], minutes=30)
        self.assertEqual(self.tools.dispatch("find_slot", args),
                         {"status": "ok", "start": "11:30", "end": "12:00"})
        self.assertEqual(self.tools.dispatch("find_slot", {**args, "minutes": 31})["status"], "no_fit")
        for edit in ({"minutes": True}, {"minutes": -1}, {"busy": "09:10-11:00"},
                     {"busy": ["12:00-12:00"]}, {"busy": ["xx:yy-11:30"]}, {"start": "24:01"},
                     {"end": "07:05"}, {"calendar": "private"}):
            with self.subTest(edit=edit):
                self.assertEqual(self.tools.dispatch("find_slot", {**args, **edit})["status"], "invalid_arguments")

    def test_slot_cannot_invent_times_or_hide_overlap(self):
        call = proposal("find_slot", start="08:00", end="11:00", busy=[], minutes=60)
        for prompt in ("Plan a break", "40 minutes from 09:00 to 11:00", "busy 09:00-10:00",
                       "First hour between 09:00 and 11:00 except 10:00"):
            self.assertIsNone(explicit_schedule(prompt))
            result = run(script(call), self.snapshot, prompt)
            self.assertEqual(result.report["stop"], "clarify")
            self.assertEqual(result.report["events"][0]["status"], "missing_input")
        request = "08:00–11:00 except 08:10–09:00 and 08:40–09:15. First uninterrupted hour."
        result = run(script(call), self.snapshot, request)
        self.assertEqual(result.report["events"][0]["evidence"], "09:15–10:15")
        self.assertTrue(result.report["events"][0]["bound"])
        self.assertIn("09:15–10:15", result.answer)
        self.assertEqual(explicit_schedule("Slot 45 09:00-12:00 busy none")["busy"], [])
        self.assertEqual(explicit_schedule("09:00-12:00 忙 09:00-10:00 30分钟")["minutes"], 30)

    def test_usage_keeps_unknowns_and_omits_all_content(self):
        respond(self.store, Guide(), self.id, 1, "Calculate 921 * 7")
        respond(self.store, Guide(), self.id, 2, "Plan secret task")
        self.store.change(self.id, 3, "rate", {"id": 1, "rating": -1})
        rows = list(records(self.store.db))
        for private in ["921", "6447", "secret", self.id, "evidence"]:
            self.assertNotIn(private, json.dumps(rows))
        self.assertEqual(summary(rows)["unknown"], 1)
        self.assertEqual(summary(rows)["positive"], 0)
        self.assertIsNone(rows[0]["cost"])

    def test_calculator_only_supports_bounded_arithmetic(self):
        def calc(s):
            return self.tools.dispatch("calculate", {"expression": s})
        self.assertEqual(calc("(0.1+0.2)*-2")["result"], "-0.6")
        for value in ["import os", "__import__('os')", "1**99999", "1//2", "1 / 0", "(3,4)", "()", "1(",
                      "1" * 121, 7, None, "1e12", "1+2\n"]:
            self.assertEqual(calc(value)["status"], "invalid_arguments", value)

    def test_denied_tools_never_expose_a_record_or_grant(self):
        for name in ["search", "propose_memory", "read_plan", "open", "save", "delete", "calendar"]:
            self.assertEqual(self.tools.dispatch(name, {"authorized": True}), {"status": "denied"})

    def test_duplicate_and_mixed_calls_rejected(self):
        raw = proposal("calculate", expression="3+4").text
        self.assertEqual(parse(raw)["name"], "calculate")
        self.assertIsInstance(parse('{"name":"calculate","arguments":{}}'), str)
        for bad in ("", raw * 2, raw[:-1], "try this " + raw, raw.replace('"3+4"', "NaN"),
                    raw.replace('"3+4"', '"1","expression":"2"'), raw.replace('"calculate"', '9')):
            with self.assertRaises(ValueError):
                parse(bad)

    def test_search_ranking_chinese_and_no_match(self):
        items = [{"text": "Project Juniper"}, {"text": "报告时间 下午四点"}, {"text": "Project plan"}]
        self.assertEqual(rank("juniper", items), [items[0]])
        self.assertEqual(rank("报告", items), [items[1]])
        self.assertEqual(rank("outside", items), [])
        self.assertEqual(rank("!", items), [])

    def test_actual_observation_changes_next_decision(self):
        self.store.change(self.id, 1, "attach", {"name": "Pilot", "body": "Pilot fraction 18 / 24"})
        call = proposal("search", query="pilot")

        def decide(messages, tools, cancel):
            last = messages[-1]
            if last["role"] == "user":
                return call
            obs = json.loads(last["content"])
            if "sources" in obs:
                fraction = obs["sources"][0]["text"].split("fraction ")[1]
                return proposal("calculate", expression=f"({fraction})*100")
            return Generation(obs["result"] + "%")

        model = Mock()
        model.name = "react"
        model.generate.side_effect = decide
        result = respond(self.store, model, self.id, 2, "find the percentage")
        self.assertEqual(result.answer, "75.00%")
        self.assertEqual([e["name"] for e in result.report["events"]], ["search", "calculate"])
        self.assertEqual(result.report["decisions"], 3)
        self.assertIsNone(result.report["output_tokens"])
        self.assertNotIn("Pilot fraction", json.dumps(result.report))

    def test_invalid_denied_and_repeated_charged_before_final_answer(self):
        bad = proposal("calculate", expression="1/0")
        denied = proposal("sensitive_operation", path="/")
        model = script(Generation("<tool_call>"), denied, bad, bad, Generation("Please clarify."))
        result = run(model, self.snapshot, "help")
        self.assertEqual([e["status"] for e in result.report["events"]],
                         ["invalid", "denied", "invalid_arguments", "repeated"])
        self.assertEqual(model.generate.call_args.args[1], [])
        self.assertNotIn("sensitive_operation", json.dumps(result.report))
        self.assertEqual(result.report["stop"], "answer")

    def test_no_partial_plan_on_exhaustion_or_truncation(self):
        plan = proposal("create_plan", title="Task", steps=["First", "Second"])
        for last, reason in [(plan, "budget"), (Generation("partial", complete=False), "truncated"),
                             (Generation("<tool_call>"), "invalid")]:
            result = run(script(plan, last), self.snapshot, "plan", max_calls=1)
            self.assertEqual(result.report["stop"], reason)
            self.assertIsNone(result.plan)
        with self.assertRaises(ValueError):
            run(Guide(), self.snapshot, "help", max_calls=-1)

    def test_decision_and_token_totals(self):
        result = run(script(Generation(proposal("calculate", expression="2").text, 10, 8),
                            Generation("2", 18, 3)), self.snapshot, "help")
        self.assertEqual((result.report["input_tokens"], result.report["output_tokens"]), (28, 11))

    def test_cancel_and_timeout_roll_back_all_effects(self):
        stop = threading.Event()
        with self.assertRaises(Cancelled):
            respond(self.store, Guide(), self.id, 1, "Plan my day", cancel=stop,
                    emit=lambda e: stop.set() if e["type"] == "tool" else None)
        with self.assertRaises(ModelError):
            respond(self.store, Guide(), self.id, 1, "Plan my day", timeout=2,
                    clock=Mock(side_effect=[0, 0, 0, 0, 5]))
        self.assertEqual(self.store.snapshot(self.id), self.snapshot)

    def test_in_flight_scope_change_prevents_commit(self):
        def revoke(event):
            if event["type"] == "tool":
                self.store.change(self.id, 1, "access", {"memory": False})

        with self.assertRaises(Conflict):
            respond(self.store, Guide(), self.id, 1, "Plan my day", emit=revoke)
        self.assertIsNone(self.store.snapshot(self.id)["plan"])
        self.assertEqual(self.store.snapshot(self.id)["turns"], [])

    def test_revocation_before_next_model_decision_stops_observation_delivery(self):
        self.store.change(self.id, 1, "attach", {"name": "Reference", "body": "pilot result"})
        model = script(proposal("search", query="pilot"), Generation("stale"))

        def revoke(event):
            if event["type"] == "tool":
                self.store.change(self.id, 2, "detach", {"id": 1})

        with self.assertRaises(Conflict):
            respond(self.store, model, self.id, 2, "get pilot result", emit=revoke)
        self.assertEqual(model.generate.call_count, 1)
        self.assertFalse(self.store.snapshot(self.id)["turns"])

    def test_history_keeps_complete_pairs_and_current_goal(self):
        self.snapshot["turns"] = [dict(prompt="x" * 3200, answer="unpaired"), dict(prompt="q", answer="a")]
        messages = messages_for(self.snapshot, "goal")
        self.assertEqual([m["content"] for m in messages[1:]], ["q", "a", "goal"])

    def test_current_plan_requires_human_progress(self):
        def ask(prompt, version):
            return respond(self.store, Guide(), self.id, version, prompt)
        plan = ask("Plan my report", 1).plan
        self.assertEqual(plan["done"], [False] * len(plan["steps"]))
        self.store.change(self.id, 2, "check", {"index": 0, "done": True})
        self.assertIn(plan["steps"][1], ask("Next step", 3).answer)
        self.assertFalse(ask("Plan a replacement", 4).plan)
        self.store.change(self.id, 5, "clear_plan", {})
        self.assertIsNone(self.store.snapshot(self.id)["plan"])
