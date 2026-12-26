import audioop
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from openai import AuthenticationError, OpenAI

from app import agent, audio, gateway, server, store

PHONE = "+12025550100"
FIXTURES = agent.ROOT / "evals" / "audio"


class Interview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr, store, "DB", store.DB)
        store.DB = Path(tmp.name) / "test.sqlite3"
        store.init()
        self.cid = store.start(PHONE, "offline")

    def say(self, text):
        with patch.object(agent, "transcribe", return_value=text):
            return store.respond(self.cid, audio.wav(bytes(32000)))

    def test_many_turns_and_explicit_close(self):
        c = store.accept(self.cid, "miles")
        self.assertEqual(c["turns"][0]["voice"], "miles")
        with self.assertRaises(store.Denied):
            store.accept(self.cid, "iris")
        for line in (
            ["A Ford pickup truck", "under twenty thousand dollars"]
            + ["I am not done yet"] * 20
            + ["Actually I prefer a Honda Civic", "under thirty thousand dollars"]
        ):
            c = self.say(line)
            self.assertEqual(c["state"], "listening", line)
            self.assertIsNone(c["row"])
        c = self.say("goodbye")
        self.assertEqual(len(agent.callers(c["turns"])), 25)
        self.assertEqual(c["row"]["make"], "honda")
        self.assertEqual(c["row"]["model"], "civic")
        self.assertIsNone(c["row"]["body_type"])
        self.assertEqual(c["row"]["budget"], "under thirty thousand dollars")
        self.assertEqual(c["proof"], {"make": 45, "model": 45, "budget": 47})
        with self.assertRaises(store.Denied):
            store.respond(self.cid, end=True)
        self.assertEqual(store.trace(self.cid)["row"], c["row"])

    def test_real_spoken_edits_and_goodbye(self):
        if not Path(
            os.getenv("VOSK_PATH", "models/vosk-model-small-en-us-0.15")
        ).exists():
            self.skipTest("Run python scripts/model.py first")
        for stem in ["clear-1", "clear-2", "larger"]:
            c = store.respond(self.cid, (FIXTURES / (stem + ".wav")).read_bytes())
            self.assertEqual(c["state"], "listening")
            self.assertIsNone(c["row"])
        c = store.respond(self.cid, (FIXTURES / "bye.wav").read_bytes())
        self.assertEqual(c["action"], "finish")
        self.assertEqual(c["row"]["budget"], "under thirty thousand dollars")
        self.assertEqual(c["proof"]["budget"], 5)

    def test_clarify_once_and_recover_later(self):
        for line in [
            "a good car",
            "not sure",
            "still unsure",
            "give me a moment",
            "I want a Toyota Corolla",
        ]:
            c = self.say(line)
            self.assertEqual(c["state"], "listening")
        self.assertEqual(sum(t["action"] == "clarify" for t in c["turns"]), 1)
        c = self.say("End the call, please.")
        self.assertEqual(c["row"]["make"], "toyota")

    def test_late_opt_out(self):
        for line in ["Ford", "under $20000", "a sedan", "actually Honda"]:
            self.assertIsNone(self.say(line)["row"])
        c = self.say("Do not call me again. Goodbye.")
        self.assertIsNone(c["row"])
        self.assertEqual(c["intent"]["intent"], "opt-out")
        self.assertEqual(store.overview()["contacts"][0]["flag"], "opt-out")

    def test_retraction(self):
        self.say("Ford")
        self.say("I changed my mind")
        c = store.respond(self.cid, end=True)
        self.assertEqual(c["intent"]["intent"], "unclear")
        self.assertIsNone(c["row"])

    def test_actual_no_preference(self):
        self.say("Toyota")
        self.say("I have no preference")
        c = self.say("That's all")
        self.assertEqual(c["row"]["intent"], "none")
        self.assertIsNone(c["row"]["make"])

    def test_discard(self):
        self.say("Honda")
        c = store.respond(self.cid, end="cancel")
        self.assertIsNone(c["row"])
        self.assertEqual(c["action"], "cancel")

    def test_empty_end(self):
        self.assertIsNone(store.respond(self.cid, end=True)["row"])

    def test_correction_in_last_turn(self):
        self.say("A Toyota Corolla")
        c = self.say("Actually a Ford Mustang. Goodbye.")
        self.assertEqual(c["row"]["model"], "mustang")
        self.assertEqual(c["proof"]["make"], 3)

    def test_neural_audio(self):
        self.assertEqual(audio.lines(), agent.PROMPT["lines"])
        for key in audio.lines():
            a, b = (audio.read(audio.clip(v, key)) for v in ("iris", "miles"))
            self.assertNotEqual(a, b)
            for x in (a, b):
                self.assertGreater(audioop.rms(x, 2), 450)
                self.assertLess(audioop.max(x, 2), 32767)

    def test_wav_bounds(self):
        audio.read(audio.wav(bytes(32000 * 120)))
        for length in (32, 32000 * 121):
            with self.assertRaises(ValueError):
                audio.read(audio.wav(bytes(length)))

    def test_bundled_voices_make_no_nongemini_cloud_request(self):
        for voice in ("iris", "miles"):
            with patch.object(gateway, "client", side_effect=AssertionError("Bundled voice must not call cloud")):
                line, sound, actual = agent.speak("budget", voice)
                self.assertEqual((line, sound, actual), (agent.PROMPT["lines"]["budget"], audio.clip(voice, "budget"), voice))
        with self.assertRaises(ValueError):
            agent.speak("budget", "coral")

    def test_reasoning_retry(self):
        seen = []

        def fake(req):
            seen.append(json.loads(req.content))
            if len(seen) == 1:
                return httpx.Response(
                    400, json={"error": {"message": "unsupported reasoning effort"}}
                )
            return httpx.Response(200, json={"output": []})

        with (
            patch.dict(os.environ, {"GAPGPT_API_KEY": "test"}),
            patch.object(
                gateway,
                "OpenAI",
                side_effect=lambda **kw: OpenAI(
                    **kw, http_client=httpx.Client(transport=httpx.MockTransport(fake))
                ),
            ),
        ):
            gateway.completion("test", [])
        self.assertEqual(len(seen), 2)
        self.assertNotIn("reasoning", seen[1])

    def test_no_retry_auth(self):
        seen = []

        def fake(req):
            seen.append(req)
            return httpx.Response(401, json={"error": {"message": "invalid"}})

        with (
            patch.dict(os.environ, {"GAPGPT_API_KEY": "test"}),
            patch.object(
                gateway,
                "OpenAI",
                side_effect=lambda **kw: OpenAI(
                    **kw, http_client=httpx.Client(transport=httpx.MockTransport(fake))
                ),
            ),
        ):
            with self.assertRaises(AuthenticationError):
                gateway.completion("test", [])
        self.assertEqual(len(seen), 1)

    def test_routes(self):
        with (
            patch.object(server, "PASSWORD", ""),
            patch.object(server, "MODE", "offline"),
            TestClient(server.app) as client,
        ):
            client.headers["X-Motorline"] = "1"
            path = "/api/call/" + self.cid
            self.assertEqual(
                client.get("/api/preview/miles").content, audio.clip("miles", "open")
            )
            self.assertEqual(
                client.post(path + "/answer", json={"voice": "coral"}).status_code, 409
            )
            self.assertEqual(
                client.post(path + "/answer", json={"voice": "miles"}).json()["state"],
                "listening",
            )
            self.assertEqual(
                client.get("/api/audio/" + self.cid + "/0").content,
                audio.clip("miles", "open"),
            )
            self.assertEqual(
                client.post(path + "/turn", content=b"nonsense").status_code, 400
            )
            self.assertEqual(client.post(path + "/discard").json()["action"], "cancel")
            self.assertEqual(client.post(path + "/end").status_code, 409)

    def test_repeat_last_question(self):
        c = self.say("I'd like a Ford")
        self.assertEqual(c["action"], "budget")
        self.say("Please repeat that.")
        t = store.trace(self.cid, True)["turns"]
        self.assertEqual(t[-1]["audio"], t[-3]["audio"])
        self.assertEqual(t[-1]["text"], t[-3]["text"])

    def test_end_after_midnight(self):
        from datetime import timedelta

        late = store.now().replace(hour=23, minute=59)
        with patch.object(store, "now", return_value=late):
            store.accept(self.cid, "miles")
            self.say("Ford")
        early = late + timedelta(minutes=2)
        with patch.object(store, "now", return_value=early):
            self.assertEqual(store.tick("offline", early, True), [])
            self.assertEqual(self.say("Under $20,000")["state"], "listening")
            self.assertEqual(self.say("goodbye")["row"]["make"], "ford")

    def test_gemini_stale_quotes(self):
        for final in [
            "Actually under $30000",
            "Actually a Honda",
            "I changed my mind",
            "No budget",
        ]:
            t = [dict(role="caller", text=s) for s in ["Ford under $20000", final]]
            old = agent.Extraction(
                intent="prefer", complete=True, make="Ford", budget="under $20000"
            )
            with patch.object(agent, "gemini", return_value=old):
                intent, _, _ = agent.extract(t, "gemini", "finish", PHONE)
            self.assertFalse(intent.complete, final)

    def test_negative_end_does_not_erase_car(self):
        self.say("A Honda Civic")
        c = self.say("I am not done yet")
        self.assertEqual(c["state"], "listening")
        self.assertEqual(self.say("Goodbye")["row"]["make"], "honda")

    def test_replacing_no_preference_in_goodbye(self):
        self.say("I have no preference")
        self.assertEqual(self.say("Actually Ford. Goodbye.")["row"]["make"], "ford")

    def test_end_with_pending_audio(self):
        self.say("I prefer a Ford")
        with patch.object(agent, "transcribe", return_value="Actually a Honda Civic"):
            c = store.respond(self.cid, audio.wav(bytes(32000)), end=True)
        self.assertEqual(c["row"]["make"], "honda")
        self.assertEqual(c["turns"][-1]["action"], "finish")
        self.assertEqual(c["turns"][-2]["role"], "caller")
        self.assertEqual(len(c["turns"]), 5)

    def test_opt_out_during_final_audio(self):
        self.say("I prefer a Ford")
        with patch.object(agent, "transcribe", return_value="Do not call me again"):
            c = store.respond(self.cid, audio.wav(bytes(32000)), end=True)
        self.assertEqual(c["action"], "opt-out")
        self.assertIsNone(c["row"])
