import http.client
import json
from threading import Event, Thread
import unittest

from personal_agent.models import Cancelled, Guide
from personal_agent.store import Store
from personal_agent.web import Server


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = Store()
        cls.server = Server(cls.store, Guide())
        cls.port = cls.server.server_port
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()
        cls.store.close()

    def request(self, path, data=None, *, method="POST", headers=None, raw=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            defaults = {"Content-Type": "application/json", "Authorization": "Bearer " + self.server.token}
            conn.request(method, path, body=raw if raw is not None else json.dumps(data or {}),
                         headers={**defaults, **(headers or {})})
            response = conn.getresponse()
            self.assertEqual(response.headers.get("Cache-Control"), "no-store")
            return response.status, response.read().decode()
        finally:
            conn.close()

    def api(self, path, payload=None):
        status, body = self.request("/api/" + path, payload)
        self.assertEqual(status, 200)
        return json.loads(body)

    def test_assets_do_not_embed_credentials_or_serve_arbitrary_paths(self):
        for path in ("/", "/app.js", "/style.css", "/mark.svg"):
            status, body = self.request(path, method="GET", headers={"Authorization": ""})
            self.assertEqual(status, 200)
            self.assertNotIn(self.server.token, body)
        for path in ("/../store.py", "/api/list", "/.env", "/?token"):
            self.assertEqual(self.request(path, method="GET")[0], 404)

    def test_auth_origin_host_media_and_json(self):
        for header in ({"Authorization": ""}, {"Authorization": "Bearer other"},
                       {"Origin": "http://example.org"}, {"Host": "example.org"}):
            self.assertEqual(self.request("/api/list", headers=header)[0], 403)
        self.assertEqual(self.request("/api/list", headers={"Content-Type": "text/plain"})[0], 400)
        for data in ("[]", "{", '{"a":1,"a":2}', '{"a":NaN}', "1" * 128001):
            self.assertEqual(self.request("/api/list", raw=data)[0], 400)
        self.assertEqual(self.request("/api/create")[0], 400)

    def test_turn_progress_version_conflict_and_rating(self):
        chat = self.api("create", dict(project="Mock", purpose="General", memory=False))
        data = dict(**chat, prompt="Calculate 3*7", request="client", version=1)
        _, raw = self.request("/api/turn", data)
        events = [json.loads(line) for line in raw.splitlines()]
        self.assertEqual([e["type"] for e in events], ["model", "tool", "model", "done"])
        self.assertEqual(events[1]["evidence"], "21")
        snapshot = self.api("open", chat)
        self.assertEqual(snapshot["version"], 2)
        rate = dict(**chat, version=2, action="rate", fields={"id": snapshot["turns"][0]["id"], "rating": 1})
        self.api("change", rate)
        self.assertEqual(self.request("/api/change", rate)[0], 409)
        self.assertEqual(self.api("open", chat)["turns"][0]["rating"], 1)

    def test_cancel_and_busy_leave_no_turn(self):
        started = Event()

        class Slow:
            name = "slow"

            def generate(self, messages, tools, cancel):
                started.set()
                cancel.wait(3)
                raise Cancelled()

        self.server.model = Slow()
        self.addCleanup(setattr, self.server, "model", Guide())
        chat = self.store.create()
        payload = dict(id=chat, version=1, request="first", prompt="wait")
        received = []
        first = Thread(target=lambda: received.append(self.request("/api/turn", payload)))
        first.start()
        try:
            self.assertTrue(started.wait(2))
            busy = self.api("turn", {**payload, "request": "second"})
            self.assertIn("Another turn", busy["error"])
            self.assertFalse(self.api("cancel", {"request": "second"})["cancelled"])
            self.assertTrue(self.api("cancel", {"request": "first"})["cancelled"])
        finally:
            first.join(5)
        self.assertFalse(first.is_alive())
        self.assertIn("cancelled", received[0][1])
        self.assertFalse(self.store.snapshot(chat)["turns"])
