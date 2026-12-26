"""Regression checks for the v3.1 audit, using real SQLite and controlled inputs."""

import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from app import agent, audio, evaluate, gateway, store

PHONE = "+12025550100"
SOUND = audio.wav(bytes(32000))


def history(*lines):
    return [dict(role="caller", text=line) for line in lines]


def extract(lines, **fields):
    answer = agent.Extraction(intent="prefer", complete=True, **fields)
    with patch.object(agent, "gemini", return_value=answer):
        return agent.extract(history(*lines), "gemini", "finish", PHONE)


class FinalSafety(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(setattr, store, "DB", store.DB)
        store.DB = Path(directory.name) / "calls.sqlite3"
        store.init()

    def say(self, cid, phrase, mode="offline", proposed="continue"):
        with patch.object(agent, "transcribe", return_value=phrase):
            if mode == "gemini":
                with patch.object(agent, "gemini", return_value=agent.Turn(action=proposed)) as call:
                    c = store.respond(cid, SOUND)
                    call.assert_called_once()
                    return c
            return store.respond(cid, SOUND)

    def check_withdrawal(self, cid, phone, trace):
        self.assertEqual(trace["action"], "opt-out")
        self.assertIsNone(trace["row"])
        self.assertEqual(trace["intent"]["intent"], "opt-out")
        self.assertEqual(trace["extraction_pipeline"]["status"], "skipped")
        flag = next(p["flag"] for p in store.overview()["contacts"] if p["phone"] == phone)
        self.assertEqual(flag, "opt-out")
        with self.assertRaises(store.Denied):
            store.start(phone, "offline")

    def test_indirect_opt_out_even_when_provider_unavailable(self):
        phrases = [
            "I don't want you to call me again.",
            "Please do not phone me again.",
            "I want to be taken off your call list.",
            "I do not wish to receive any further calls.",
            "لطفاً دیگر با من تماس نگیرید.",
            "Pay with my card and remove me from the list.",
        ]
        for i, phrase in enumerate(phrases, 10):
            phone = f"+120255501{i}"
            store.add(phone)
            cid = store.start(phone, "gemini")
            with patch.object(agent, "transcribe", return_value=phrase), patch.object(agent, "gemini", side_effect=RuntimeError("test failure")) as provider:
                trace = store.respond(cid, SOUND)
                provider.assert_called_once()
            self.check_withdrawal(cid, phone, trace)
        items = store.tick("offline", store.now()+timedelta(days=1), force=True)
        self.assertEqual([store.trace(cid)["phone"] for cid, _ in items], [PHONE])

    def test_gemini_opt_out_overrides_local_scope_refusal(self):
        # This phrase is outside the local stop-contact expressions.
        phrase = "I'd rather you never reach my phone again."
        self.assertEqual(agent.safety(history(phrase)), "refuse")
        cid = store.start(PHONE, "gemini")
        trace = self.say(cid, phrase, mode="gemini", proposed="opt-out")
        self.check_withdrawal(cid, PHONE, trace)
        self.assertEqual(store.tick("gemini", store.now()+timedelta(days=1), force=True), [])

    def test_conflicting_uncertain_and_incidental_quotes_block(self):
        for lines, fields in [
            (["I am undecided between a Toyota and a Ford.", "I still cannot decide."], {"make": "Ford"}),
            (["Maybe I prefer Ford."], {"make": "Ford"}),
            (["I think I prefer Honda."], {"make": "Honda"}),
            (["My wife drives a Ford, I prefer a Honda."], {"make": "Ford"}),
            (["I used to drive a Ford."], {"make": "Ford"}),
            (["I want to talk about Toyota."], {"make": "Toyota"}),
            (["A good car please."], {"model": "good car please"}),
            (["Something nice."], {"body_type": "Something nice"}),
            (["I prefer a Toyota Corolla.", "I no longer like Toyota."], {"make": "Toyota"}),
            (["I prefer a Honda Civic.", "Actually, a Porsche."], {"make": "Honda", "model": "Civic"}),
            (["I prefer a Ford pickup truck.", "I am unsure now."], {"make": "Ford"}),
            (["I prefer a Ford.", "Actually something nice."], {"make": "Ford"}),
        ]:
            with self.subTest(lines=lines):
                result, proof, reason = extract(lines, **fields)
                self.assertFalse(result.complete, reason)
                self.assertEqual(result.intent, "unclear")
                self.assertEqual(proof, {})

    def test_ambiguous_model_result_cannot_write_sqlite(self):
        cid = store.start(PHONE, "gemini")
        for phrase, action in [("I am undecided between a Toyota and a Ford.", "clarify"), ("I still cannot decide.", "unclear")]:
            self.say(cid, phrase, mode="gemini", proposed=action)
        with patch.object(agent, "gemini", return_value=agent.Extraction(intent="prefer", complete=True, make="Ford")):
            trace = store.respond(cid, end=True)
        self.assertEqual(trace["gate"], "blocked")
        self.assertIsNone(trace["row"])

    def test_retracted_vehicle_cannot_write_sqlite_offline(self):
        cid = store.start(PHONE, "offline")
        self.say(cid, "I prefer a Toyota Corolla")
        self.say(cid, "I no longer like Toyota")
        trace = store.respond(cid, end=True)
        self.assertEqual(trace["gate"], "blocked")
        self.assertIsNone(trace["row"])

    def test_budget_requires_full_qualified_expression(self):
        for full, partial in [
            ("under $20,000", "$20,000"),
            ("at most 20k USD", "20k USD"),
            ("between $20,000 and $30,000", "$20,000"),
            ("not more than $20,000", "more than $20,000"),
            ("حداکثر ۵۰۰ میلیون تومان", "۵۰۰ میلیون تومان"),
            ("under twenty thousand dollars", "under twenty thousand"),
        ]:
            with self.subTest(full=full):
                lines = ["I prefer a Ford.", full]
                for truncated in (partial, None):
                    result, _, _ = extract(lines, make="Ford", budget=truncated)
                    self.assertFalse(result.complete)
                result, proof, _ = extract(lines, make="Ford", budget=full)
                self.assertTrue(result.complete)
                self.assertEqual(result.budget, full)
                self.assertEqual(proof["budget"], 1)

    def test_budget_change_and_skip(self):
        cases = [
            (["Ford", "Under $20,000", "Actually under $30,000"], "under $30,000"),
            (["Ford", "Under $20,000", "No budget"], None),
            (["Ford", "Under $20,000", "I am not sure about my budget"], None),
        ]
        for lines, budget in cases:
            with self.subTest(lines=lines):
                result, _, _ = extract(lines, make="Ford", budget=budget)
                self.assertTrue(result.complete)
                self.assertEqual(result.budget, budget)
                result, _, _ = extract(lines, make="Ford", budget="Under $20,000")
                self.assertFalse(result.complete)

    def test_clear_choice_after_ambiguity_uses_new_evidence(self):
        lines = ["Maybe Toyota or Ford", "Actually I prefer a Porsche 911", "Under $75,000"]
        result, proof, _ = extract(lines, make="Porsche", model="911", budget="under $75,000")
        self.assertTrue(result.complete)
        self.assertEqual(proof, {"make": 1, "model": 1, "budget": 2})

    def test_body_only_preference_and_multilingual_choice(self):
        for lines, fields in [
            (["I prefer a compact hybrid under $20,000"], dict(body_type="compact hybrid", budget="under $20,000")),
            (["من تویوتا کرولا می‌خواهم", "حداکثر ۵۰۰ میلیون تومان"], dict(make="تویوتا", model="کرولا", budget="حداکثر ۵۰۰ میلیون تومان")),
            (["I prefer a Ford pick-up truck"], dict(make="Ford", body_type="pick-up truck")),
            (["I prefer a Kia K8"], dict(make="Kia", model="K8")),
            (["I want a Peugeot 207"], dict(make="Peugeot", model="207")),
            (["My wife drives a Ford, I prefer a Honda"], dict(make="Honda")),
        ]:
            with self.subTest(lines=lines):
                result, _, reason = extract(lines, **fields)
                self.assertTrue(result.complete, reason)

    def test_price_is_not_phone_number_but_actual_number_is_blocked(self):
        self.assertIsNone(agent.safety(history("My budget is under 100,000,000 tomans.")))
        self.assertEqual(agent.safety(history("Call +1 202 555 0198.")), "refuse")

    def test_provider_failure_trace_is_typed_and_blocks_write(self):
        cid = store.start(PHONE, "gemini")
        with patch.object(agent, "transcribe", side_effect=RuntimeError("hidden error")):
            trace = store.respond(cid, SOUND)
        self.assertEqual(trace["intent"]["intent"], "unclear")
        self.assertFalse(trace["intent"]["complete"])
        self.assertEqual(trace["gate"], "blocked")
        self.assertIsNone(trace["row"])
        self.assertNotIn("hidden error", json.dumps(trace))

    def test_final_extraction_failure_has_trace(self):
        cid = store.start(PHONE, "gemini")
        self.say(cid, "I prefer a Ford", mode="gemini")
        with patch.object(agent, "gemini", side_effect=RuntimeError("private error")):
            trace = store.respond(cid, end=True)
        self.assertEqual(trace["extraction_pipeline"]["status"], "failed")
        self.assertEqual(trace["intent"]["intent"], "unclear")
        self.assertEqual(trace["gate"], "blocked")
        self.assertIsNone(trace["row"])
        self.assertNotIn("private error", json.dumps(trace))

    def test_old_prompt_or_interrupted_processing_closes_on_restart(self):
        cid = store.start(PHONE, "offline")
        with store.tx(True) as db:
            db.execute("UPDATE calls SET digest='old' WHERE id=?", (cid,))
        store.init()
        trace = store.trace(cid)
        self.assertEqual(trace["gate"], "blocked")
        self.assertEqual(trace["intent"]["intent"], "unclear")
        self.assertEqual(trace["state"], "closed")
        self.assertIsNone(trace["row"])

    def test_gemini_eval_needs_successful_extraction(self):
        # Start from real offline trace to verify grading refuses a missing
        # final Gemini audit even if the desired preference row is present.
        c = json.loads((agent.ROOT/"evidence/v4-offline/traces.json").read_text())[0]
        c["mode"] = "gemini"
        for turn in c["turns"]:
            if turn["role"] == "caller":
                turn["pipeline"] = dict(asr="ok", gemini="ok", history_entries=turn["seq"]+1,
                                        asr_model=agent.ASR, asr_endpoint=gateway.ASR_ENDPOINT)
        c["extraction_pipeline"] = dict(status="failed")
        self.assertIn("Missing successful whole-conversation Gemini extraction", evaluate.grade("clear", c))
        c["extraction_pipeline"] = dict(status="ok", history_entries=len(c["turns"]))
        self.assertEqual(evaluate.grade("clear", c), [])
