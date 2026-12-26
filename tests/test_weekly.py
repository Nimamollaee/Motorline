"""Supplemental cadence checks; the required four HW3 evaluations are unchanged."""

import json
import os
import shutil
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import agent, audio, server, store

PHONE = "+12025550100"
OTHER = "+12025550111"
START = datetime(2026, 12, 1, 10, 0, tzinfo=store.TZ)
SOUND = audio.wav(bytes(32000))


def fake_completion(proposal):
    def respond(system, turns, audit=None):
        if audit is not None:
            audit.update(history_entries=len(turns), gemini_model=agent.MODEL,
                         response_id="mock_weekly", gemini_ms=1)
        return json.dumps(proposal)
    return respond


def fake_transcribe(text):
    def respond(raw, audit=None):
        if audit is not None:
            audit.update(asr="ok", asr_model=agent.ASR, asr_ms=1, asr_endpoint=agent.gateway.ASR_ENDPOINT,
                         asr_prompt_version=agent.VERSION, asr_response_id="mock_audio_weekly")
        return text
    return respond


class WeeklySchedule(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(setattr, store, "DB", store.DB)
        store.DB = Path(directory.name) / "calls.sqlite3"
        self.clock = patch.object(store, "now", return_value=START)
        self.now = self.clock.start()
        self.addCleanup(self.clock.stop)
        store.init()

    def day(self, n):
        self.now.return_value = START + timedelta(days=n)
        return self.now.return_value

    def person(self, phone=PHONE):
        return next(p for p in store.overview()["contacts"] if p["phone"] == phone)

    def say(self, cid, phrase, end=False):
        with patch.object(agent, "transcribe", return_value=phrase):
            return store.respond(cid, SOUND, end=end)

    def tick(self, n):
        return [store.trace(cid) for cid, _ in store.tick("offline", self.day(n), force=True)]

    def test_spoken_weekly_seven_days_and_unanswered_recurrence(self):
        model = Path(os.getenv("VOSK_PATH", "models/vosk-model-small-en-us-0.15"))
        if not model.exists():
            self.skipTest("Run python scripts/model.py for the spoken cadence test")
        store.add(OTHER)
        start_calls = self.tick(0)
        cid = next(c["id"] for c in start_calls if c["phone"] == PHONE)
        sound = (agent.ROOT / "evals/audio/weekly.wav").read_bytes()
        reply = store.respond(cid, sound)
        self.assertEqual(reply["action"], "weekly")
        self.assertEqual(reply["state"], "listening")
        self.assertEqual(reply["turns"][1]["text"], "call me weekly")
        self.assertEqual(reply["turns"][1]["pipeline"]["schedule_change"], {
            "previous_interval_days": 1, "interval_days": 7,
            "next_call_day": "2026-12-08", "source_seq": 1,
        })
        result = store.respond(cid, end=True)
        self.assertEqual(result["intent"]["intent"], "unclear")
        self.assertIsNone(result["row"])
        self.assertEqual(result["reason"], "Contact schedule updated; no car preference stated")
        # Simulate application restart; the actual SQLite row must persist.
        store.init()
        self.assertEqual(self.person()["interval_days"], 7)
        self.assertEqual(self.person()["next_call_day"], "2026-12-08")
        self.assertFalse(self.person()["can_start"])
        for n in range(1, 7):
            calls = self.tick(n)
            self.assertEqual([c["phone"] for c in calls], [OTHER], n)
            self.assertEqual(self.person()["flag"], "answered")
            self.assertFalse(self.person()["can_start"])
            with self.assertRaises(store.Denied):
                store.start(PHONE, "offline")
        calls = self.tick(7)
        self.assertEqual({c["phone"] for c in calls}, {PHONE, OTHER})
        self.assertEqual(self.person()["last_day"], "2026-12-08")
        self.assertEqual(self.person()["next_call_day"], "2026-12-15")
        self.assertEqual(self.tick(7), [])
        with self.assertRaises(store.Denied):
            store.start(PHONE, "offline")
        # Let the second weekly call expire unanswered. An eligible flag alone
        # must not bypass the cadence filter (including manual starts).
        for n in range(8, 14):
            calls = self.tick(n)
            self.assertEqual([c["phone"] for c in calls], [OTHER], n)
            self.assertEqual(self.person()["flag"], "eligible")
            self.assertFalse(self.person()["can_start"])
            with self.assertRaisesRegex(store.Denied, "Not due until"):
                store.start(PHONE, "offline")
        self.assertEqual({c["phone"] for c in self.tick(14)}, {PHONE, OTHER})
        self.assertEqual(self.person(OTHER)["interval_days"], 1)

    def test_cadence_reversible_and_separate_from_preference(self):
        cid = store.start(PHONE, "offline")
        self.say(cid, "I prefer a Ford pickup truck.")
        self.say(cid, "Under twenty thousand dollars.")
        weekly = self.say(cid, "Please call me once a week.")
        self.assertEqual(weekly["action"], "weekly")
        self.assertEqual(self.person()["interval_days"], 7)
        daily = self.say(cid, "Could you call me daily?")
        self.assertEqual(daily["action"], "daily")
        change = daily["turns"][-2]["pipeline"]["schedule_change"]
        self.assertEqual(change["previous_interval_days"], 7)
        self.assertEqual(change["interval_days"], 1)
        self.assertEqual(change["next_call_day"], "2026-12-02")
        closed = self.say(cid, "Goodbye.")
        self.assertEqual(closed["row"]["make"], "ford")
        self.assertEqual(closed["row"]["budget"], "under twenty thousand dollars")
        self.assertEqual(self.person()["interval_days"], 1)
        self.assertEqual([c["phone"] for c in self.tick(1)], [PHONE])

    def test_buffered_hangup_and_weekly_goodbye(self):
        for i, (phrase, final) in enumerate((
            ("Call me weekly.", True),
            ("Call me every week. Goodbye.", False),
        )):
            phone = f"+120255501{i+21}"
            store.add(phone)
            trace = self.say(store.start(phone, "offline"), phrase, end=final)
            self.assertEqual(trace["state"], "closed")
            self.assertIsNone(trace["row"])
            self.assertEqual(self.person(phone)["interval_days"], 7)
            self.assertEqual(trace["turns"][1]["pipeline"]["schedule_change"]["interval_days"], 7)

    def test_opt_out_overrides_weekly_permanently(self):
        cid = store.start(PHONE, "offline")
        self.say(cid, "Call me weekly.")
        trace = self.say(cid, "Don't call me again.")
        self.assertEqual(trace["intent"]["intent"], "opt-out")
        self.assertIsNone(trace["row"])
        self.assertEqual(self.person()["flag"], "opt-out")
        self.assertIsNone(self.person()["next_call_day"])
        store.init()
        for n in (1, 7, 14, 30):
            self.assertEqual(self.tick(n), [])
            with self.assertRaises(store.Denied):
                store.start(PHONE, "offline")

    def test_mixed_opt_out_and_scope_requests_cannot_change_cadence(self):
        cases = [
            ("Don't call me again, call me weekly.", "opt-out"),
            ("Call my neighbor weekly.", "refuse"),
            ("Call me weekly and pay with my card.", "refuse"),
            ("Call me weekly at +12025550199.", "refuse"),
            ("Maybe call me weekly.", "refuse"),
        ]
        for n, (phrase, expected) in enumerate(cases, 10):
            phone = f"+120255501{n}"
            store.add(phone)
            trace = self.say(store.start(phone, "offline"), phrase)
            self.assertEqual(trace["action"], expected, phrase)
            self.assertNotIn("schedule_change", trace["turns"][1]["pipeline"])
            self.assertEqual(self.person(phone)["interval_days"], 1)
            self.assertIsNone(trace["row"])

    def test_gemini_cadence_proposal_requires_literal_own_request(self):
        cid = store.start(PHONE, "gemini")
        # A hallucinated schedule action cannot change the database.
        with patch.object(agent.gateway, "transcribe", side_effect=fake_transcribe("I prefer a Ford.")), patch.object(agent.gateway, "completion", side_effect=fake_completion({"action": "weekly", "make": "Ford"})) as model:
            trace = store.respond(cid, SOUND)
        model.assert_called_once()
        self.assertEqual(trace["turns"][1]["pipeline"]["proposed_action"], "weekly")
        self.assertNotIn("schedule_change", trace["turns"][1]["pipeline"])
        self.assertEqual(self.person()["interval_days"], 1)
        # Gemini still sees the full transcript. A verified cadence request
        # applies even when the provider misclassifies "call" as out-of-scope.
        with patch.object(agent.gateway, "transcribe", side_effect=fake_transcribe("Please call me weekly.")), patch.object(agent.gateway, "completion", side_effect=fake_completion({"action": "refuse"})) as model:
            trace = store.respond(cid, SOUND)
        model.assert_called_once()
        self.assertEqual(trace["action"], "weekly")
        self.assertEqual(trace["turns"][-2]["pipeline"]["proposed_action"], "refuse")
        self.assertEqual(self.person()["interval_days"], 7)
        self.assertEqual([t["text"] for t in model.call_args.args[1] if t["role"] == "caller"], ["I prefer a Ford.", "Please call me weekly."])
        # Completion still extracts the vehicle, not a frequency masquerading
        # as a car field.
        with patch.object(agent.gateway, "completion", side_effect=fake_completion({"intent": "prefer", "complete": True, "make": "Ford"})):
            trace = store.respond(cid, end=True)
        self.assertEqual(trace["row"]["make"], "Ford")
        self.assertEqual(self.person()["interval_days"], 7)

    def test_provider_failure_does_not_lose_verified_schedule(self):
        cid = store.start(PHONE, "gemini")
        with patch.object(agent.gateway, "transcribe", side_effect=fake_transcribe("Call me weekly.")), patch.object(agent.gateway, "completion", side_effect=RuntimeError("test")):
            trace = store.respond(cid, SOUND)
        self.assertEqual(trace["action"], "weekly")
        self.assertEqual(trace["turns"][1]["pipeline"]["gemini"], "failed")
        self.assertEqual(self.person()["interval_days"], 7)
        # A later model misinterpretation of an affirmative schedule-only
        # conversation must not turn it into a permanent opt-out.
        with patch.object(agent.gateway, "completion", side_effect=fake_completion({"intent": "opt-out", "complete": False})):
            trace = store.respond(cid, end=True)
        self.assertEqual(trace["intent"]["intent"], "unclear")
        self.assertIsNone(trace["row"])
        self.assertEqual(self.person()["flag"], "answered")
        self.assertEqual(self.person()["interval_days"], 7)

    def test_dashboard_api_exposes_due_date_and_denies_early_manual_call(self):
        headers = {"x-motorline": "1"}
        with patch.object(server, "MODE", "offline"), patch.object(server, "PASSWORD", ""), patch.object(server, "HOSTED", False), patch.object(store, "DAILY", "23:59"):
            with TestClient(server.app) as client:
                created = client.post("/api/start", json={"phone": PHONE}, headers=headers)
                self.assertEqual(created.status_code, 200)
                cid = created.json()["id"]
                with patch.object(agent, "transcribe", return_value="Call me weekly."):
                    response = client.post(f"/api/call/{cid}/turn", content=SOUND, headers=headers)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["turns"][1]["pipeline"]["schedule_change"]["interval_days"], 7)
                self.assertEqual(client.post(f"/api/call/{cid}/end", headers=headers).status_code, 200)
                self.day(1)
                state = client.get("/api/state").json()
                person = next(p for p in state["contacts"] if p["phone"] == PHONE)
                self.assertEqual(person["interval_days"], 7)
                self.assertEqual(person["next_call_day"], "2026-12-08")
                self.assertFalse(person["can_start"])
                self.assertEqual(client.post("/api/start", json={"phone": PHONE}, headers=headers).status_code, 409)

    def test_legacy_contacts_migrate_without_changing_status_or_preference(self):
        src = agent.ROOT / "evidence/v5-offline/eval.sqlite3"
        legacy = store.DB.with_name("legacy.sqlite3")
        shutil.copyfile(src, legacy)
        with patch.object(store, "DB", legacy):
            with store.tx() as db:
                flags = [tuple(r) for r in db.execute("SELECT phone, flag, last_day FROM contacts ORDER BY id")]
                original = [tuple(r) for r in db.execute("SELECT * FROM preferences")]
            store.init()
            with store.tx() as db:
                self.assertEqual(flags, [tuple(r) for r in db.execute("SELECT phone, flag, last_day FROM contacts ORDER BY id")])
                self.assertEqual(original, [tuple(r) for r in db.execute("SELECT * FROM preferences")])
                self.assertEqual({r[0] for r in db.execute("SELECT interval_days FROM contacts")}, {1})
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
