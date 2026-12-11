import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hexora import ai  # noqa: E402


class FakeOllama(BaseHTTPRequestHandler):
    pulled = set()
    last_chat = None

    def log_message(self, *a):
        pass

    def _json(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/version":
            return self._json({"version": "0.13.0"})
        if self.path == "/api/tags":
            return self._json({"models": [{"name": n} for n in sorted(self.pulled)]})
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/pull":
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            for line in ({"status": "pulling manifest"}, {"status": "downloading", "total": 100, "completed": 50},
                         {"status": "downloading", "total": 100, "completed": 100}, {"status": "success"}):
                self.wfile.write((json.dumps(line) + "\n").encode())
            FakeOllama.pulled.add(body["model"])
            return
        if self.path == "/api/chat":
            FakeOllama.last_chat = body
            return self._json({"message": {"role": "assistant", "content": "<think>hmm</think>**Merhaba!** Nasılsın?"}})
        self._json({})


class LocalAITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.old = ai.BASE
        ai.BASE = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        ai.BASE = cls.old
        cls.srv.shutdown()

    def test_pull_and_chat(self):
        a = ai.LocalAI()
        self.assertTrue(a.running())
        steps = []
        self.assertTrue(a.pull("gemma3:4b", lambda t, f: steps.append(f)))
        self.assertIn(1.0, steps)
        self.assertTrue(a.has("gemma3:4b"))
        out = a.chat("gemma3:4b", ai.system_prompt("Orhan", "kanka"), [{"role": "user", "content": "selam"}], "nasılsın")
        self.assertEqual(out, "Merhaba! Nasılsın?")  # no thinking, no markdown: it is read aloud
        sent = FakeOllama.last_chat
        self.assertEqual(sent["messages"][0]["role"], "system")
        self.assertIn("Orhan", sent["messages"][0]["content"])
        self.assertEqual(sent["messages"][-1]["content"], "nasılsın")
        self.assertFalse(sent["stream"])

    def test_model_choice(self):
        self.assertIn(ai.suggested(), ("light", "balanced"))
        self.assertEqual(ai.tag_for("balanced"), "gemma3:4b")
        self.assertEqual(ai.tag_for("qwen3:8b"), "qwen3:8b")


if __name__ == "__main__":
    unittest.main()


class HomeTest(unittest.TestCase):
    """Philips Hue and Home Assistant calls, against a fake bridge/server."""

    def setUp(self):
        import http.server
        calls = self.calls = []

        class H(http.server.BaseHTTPRequestHandler):
            def _body(self):
                n = int(self.headers.get("Content-Length") or 0)
                return json.loads(self.rfile.read(n)) if n else None

            def _send(self, obj):
                data = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path.endswith("/groups"):
                    return self._send({"1": {"name": "Salon", "type": "Room"}})
                if self.path.endswith("/lights"):
                    return self._send({"3": {"name": "Masa lambası"}})
                if self.path == "/api/states":
                    calls.append(("auth", self.headers.get("Authorization")))
                    return self._send([{"entity_id": "switch.kahve", "attributes": {"friendly_name": "Kahve"}},
                                       {"entity_id": "sensor.x", "attributes": {}},
                                       {"entity_id": "climate.klima", "attributes": {"friendly_name": "Klima"}}])
                self._send({})

            def do_PUT(self):
                calls.append(("PUT", self.path, self._body()))
                self._send([{"success": {}}])

            def do_POST(self):
                calls.append(("POST", self.path, self._body()))
                self._send([])

            def log_message(self, *a):
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        host = f"127.0.0.1:{self.srv.server_address[1]}"
        from hexora.home import Home
        self.home = Home({"hue_ip": host, "hue_key": "k", "ha_url": f"http://{host}", "ha_token": "tok"})

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def test_list_and_switch(self):
        devs = self.home.devices()
        self.assertEqual([d["id"] for d in devs], ["hue:g:1", "hue:l:3", "ha:switch.kahve", "ha:climate.klima"])
        self.assertIn(("auth", "Bearer tok"), self.calls)
        self.assertEqual(self.home.set(["hue:g:1"], on=False), 1)
        self.assertEqual(self.calls[-1], ("PUT", "/api/k/groups/1/action", {"on": False}))
        self.home.set(["hue:l:3"], bri=50, color="mavi")
        self.assertEqual(self.calls[-1][2], {"on": True, "bri": 127, "hue": 46920, "sat": 254})
        self.home.set(["ha:switch.kahve"], on=True)
        self.assertEqual(self.calls[-1], ("POST", "/api/services/switch/turn_on", {"entity_id": "switch.kahve"}))
        self.home.set(["ha:climate.klima"], temp=22.0)
        self.assertEqual(self.calls[-1][1:], ("/api/services/climate/set_temperature",
                                              {"entity_id": "climate.klima", "temperature": 22.0}))
