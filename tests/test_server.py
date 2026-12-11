import http.client
import json
import os
import shutil
import ssl
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hexora import ears  # noqa: E402
from hexora.server import PhoneServer, ensure_cert  # noqa: E402


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        cls.srv = PhoneServer({}, 0, ensure_cert(cls.dir, ["127.0.0.1"]))
        cls.srv.on_ask = lambda text, dev, pc: {"text": "cevap: " + text, "ok": True}
        cls.srv.on_hear = lambda pcm: f"{len(pcm)} bayt"
        cls.srv.make_audio = lambda text: b"ID3fake-mp3"
        cls.port = cls.srv.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.stop()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def req(self, method, path, body=None, token=None, raw=None):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        c = http.client.HTTPSConnection("127.0.0.1", self.port, context=ctx, timeout=30)
        h = {"Content-Type": "application/json"}
        if token:
            h["X-Token"] = token
        c.request(method, path, raw if raw is not None else (json.dumps(body) if body is not None else None), h)
        r = c.getresponse()
        data = r.read()
        c.close()
        ct = r.getheader("Content-Type", "")
        return r.status, (json.loads(data) if ct.startswith("application/json") and data else data)

    def pair(self):
        st, j = self.req("POST", "/api/pair", {"code": self.srv.pair_code, "name": "Android"})
        self.assertEqual(st, 200)
        return j["token"]

    def test_ask_and_audio(self):
        self.assertEqual(self.req("POST", "/api/ask", {"text": "selam"})[0], 401)
        tok = self.pair()
        st, j = self.req("POST", "/api/ask", {"text": "saat kaç"}, tok)
        self.assertEqual(j["text"], "cevap: saat kaç")
        st, mp3 = self.req("GET", j["audio"], token=tok)
        self.assertEqual((st, mp3), (200, b"ID3fake-mp3"))
        self.assertEqual(self.req("GET", j["audio"])[0], 401)

    def test_hear(self):
        tok = self.pair()
        st, j = self.req("POST", "/api/hear", token=tok, raw=b"\0" * 3200)
        self.assertEqual(j["text"], "3200 bayt")
        st, _ = self.req("POST", "/api/hear", token=tok, raw=b"\0" * (16000 * 2 * 16))
        self.assertEqual(st, 413)

    def test_events(self):
        tok = self.pair()
        st, j = self.req("GET", "/api/state", token=tok)
        v = j["v"]
        self.srv.event("reminder", "Çay!", audio=True)
        st, j = self.req("GET", f"/api/state?since={v}", token=tok)
        self.assertEqual([e["text"] for e in j["events"]], ["Çay!"])
        self.assertTrue(j["events"][0]["audio"].startswith("/api/say/"))


class EarsTest(unittest.TestCase):
    def test_wake_variants_and_earcons(self):
        v = ears.wake_variants("hexora")
        self.assertIn("hey hexora", v)
        self.assertNotIn("hexora", v)  # never the word alone
        for k in ("wake", "done", "error", "alarm"):
            x = ears.earcon(k)
            self.assertGreater(len(x), 100)
            self.assertLessEqual(abs(x).max(), 1.0)
        self.assertFalse(ears.model_ready(tempfile.mkdtemp()))


class SoundAlikeTest(unittest.TestCase):
    """'Hexora' is not a dictionary word; the models write it as the nearest real words."""

    def w(self, *items):
        return {"result": [{"word": a, "conf": c, "start": s, "end": e} for a, c, s, e in items]}

    def test_spellings(self):
        j = ears.WakeJudge("hexora")
        self.assertTrue(j.judge(self.w(("hey", .99, 1.0, 1.25), ("hexora", .99, 1.27, 1.8)), .08, .005))
        self.assertTrue(j.judge(self.w(("hey", .99, 1.0, 1.25), ("hek", .95, 1.27, 1.45), ("sora", .95, 1.45, 1.8)), .08, .005))
        self.assertTrue(j.judge(self.w(("hey", .99, 1.0, 1.25), ("hex", .95, 1.27, 1.5), ("aura", .95, 1.5, 1.9)), .08, .005))
        # close enough: 'hep sora'
        self.assertTrue(j.judge(self.w(("hey", .99, 1.0, 1.25), ("hep", .95, 1.27, 1.45), ("sora", .95, 1.45, 1.8)), .08, .005))
        # other speech does not wake
        self.assertFalse(j.judge(self.w(("hey", .99, 1.0, 1.25), ("hadi", .95, 1.27, 1.6)), .08, .005))
        self.assertFalse(j.judge(self.w(("sora", .99, 1.0, 1.25),), .08, .005))
        self.assertFalse(j.judge(self.w(("hek", .95, 1.27, 1.45), ("sora", .95, 1.45, 1.8)), .08, .005))
        # strict allows no difference
        self.assertFalse(ears.WakeJudge("hexora", "strict").judge(
            self.w(("hey", .99, 1.0, 1.25), ("hep", .99, 1.27, 1.45), ("sora", .99, 1.45, 1.8)), .08, .005))

    def test_real_word_gets_no_slack(self):
        j = ears.WakeJudge("tuna")
        self.assertFalse(j.judge(self.w(("hey", .99, 1.0, 1.25), ("tura", .99, 1.27, 1.7)), .08, .005))

    def test_grammar_uses_known_spellings(self):
        e = ears.Ears.__new__(ears.Ears)
        e.s = {"wake_word": "hexora"}
        e._vocab = lambda: {"hey", "hek", "sora", "ek", "bir"}
        g = e._wake_grammar()
        self.assertIn("hey hek sora", g)
        self.assertIn("hey ek sora", g)
        self.assertNotIn("hey hexora", g)
        self.assertTrue(e.wake_known())


class WakeJudgeTest(unittest.TestCase):
    def words(self, *ws):
        return {"result": [dict(word=w, conf=c, start=s, end=e) for w, c, s, e in ws]}

    def test_only_a_clear_hey_hexora_wakes(self):
        j = ears.WakeJudge("hexora", "normal")
        good = self.words(("hey", 0.97, 1.0, 1.25), ("hexora", 0.95, 1.27, 1.7))
        self.assertTrue(j.judge(good, peak=0.08, floor=0.005))
        # the word alone, no "hey"
        self.assertFalse(j.judge(self.words(("hexora", 1.0, 1.0, 1.4)), 0.08, 0.005))
        # another word in front
        self.assertFalse(j.judge(self.words(("bir", 0.9, 1.0, 1.2), ("hexora", 0.99, 1.2, 1.6)), 0.08, 0.005))
        # unsure recognizer (a noise forced onto the phrase)
        self.assertFalse(j.judge(self.words(("hey", 0.6, 1.0, 1.25), ("hexora", 0.7, 1.27, 1.7)), 0.08, 0.005))
        # a click: far too short
        self.assertFalse(j.judge(self.words(("hey", 0.99, 1.0, 1.03), ("hexora", 0.99, 1.03, 1.08)), 0.08, 0.005))
        # quiet, not louder than the room
        self.assertFalse(j.judge(good, peak=0.01, floor=0.008))
        # "hey hexora" at the end of a sentence still counts
        long = self.words(("tamam", 0.9, 0.2, 0.6), ("hey", 0.95, 1.0, 1.25), ("hexora", 0.95, 1.27, 1.7))
        self.assertTrue(j.judge(long, 0.08, 0.005))
        strict = ears.WakeJudge("hexora", "strict")
        self.assertFalse(strict.judge(self.words(("hey", 0.9, 1.0, 1.25), ("hexora", 0.9, 1.27, 1.7)), 0.08, 0.005))


if __name__ == "__main__":
    unittest.main()
