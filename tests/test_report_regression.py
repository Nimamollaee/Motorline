"""Reproduce the v4 live-report transcript with controlled Gemini proposals."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import agent, audio, store

PHONE = "+12025550100"
TURNS = [
    dict(role="agent", text=agent.PROMPT["lines"]["open"]),
    dict(role="caller", text="I prefer a Ford pickup truck."),
    dict(role="agent", text=agent.PROMPT["lines"]["budget"]),
    dict(role="caller", text="Under twenty thousand dollars."),
    dict(role="agent", text=agent.PROMPT["lines"]["confirm"]),
    dict(role="agent", text=agent.PROMPT["lines"]["finish"]),
]


def proposal(**overrides):
    fields = dict(intent="prefer", complete=True, make="Ford", body_type="pickup truck", budget="Under twenty thousand dollars")
    return agent.Extraction(**(fields | overrides))


class ReportRegression(unittest.TestCase):
    def extract(self, responses, turns=TURNS):
        audit = {}
        with patch.object(agent, "gemini", side_effect=responses) as provider:
            obj, proof, reason = agent.extract(turns, "gemini", "finish", PHONE, audit)
        return obj, proof, reason, audit, provider

    def test_numeric_and_punctuation_variants_preserve_literal_evidence(self):
        for budget in ("under $20,000", "Under twenty thousand dollars.", "under 20k dollars", "under 20 thousand dollars"):
            with self.subTest(budget=budget):
                obj, proof, _, audit, provider = self.extract([proposal(budget=budget, make="Ford.")])
                self.assertTrue(obj.complete)
                self.assertEqual(obj.budget, "under twenty thousand dollars")
                self.assertEqual(proof, {"make": 1, "body_type": 1, "budget": 3})
                self.assertEqual(audit["proposal"]["budget"], budget)
                self.assertEqual(audit["literalized"]["budget"], obj.budget)
                provider.assert_called_once()

    def test_changed_amount_qualifier_currency_or_range_never_pass(self):
        for budget in ("under $25,000", "$20,000", "over $20,000", "under €20,000", "under twenty thousand", "between $20,000 and $30,000"):
            with self.subTest(budget=budget):
                obj, proof, reason, audit, provider = self.extract([proposal(budget=budget), proposal(budget=budget)])
                self.assertFalse(obj.complete)
                self.assertEqual(proof, {})
                self.assertIn("budget", reason)
                self.assertEqual(audit["repair"]["proposal"]["budget"], budget)
                self.assertEqual(provider.call_count, 2)

    def test_missing_body_or_budget_can_be_repaired_once(self):
        for bad in (proposal(body_type=None), proposal(budget=None), proposal(intent="unclear", complete=False, make=None, body_type=None, budget=None)):
            with self.subTest(bad=bad):
                obj, proof, _, audit, provider = self.extract([bad, proposal()])
                self.assertTrue(obj.complete)
                self.assertEqual(obj.body_type, "pickup truck")
                self.assertEqual(proof["budget"], 3)
                self.assertEqual(audit["proposal"], bad.model_dump())
                self.assertEqual(audit["repair"]["proposal"]["intent"], "prefer")
                self.assertEqual(provider.call_count, 2)
                self.assertEqual(provider.call_args.args[0], TURNS)
                self.assertEqual(provider.call_args.kwargs["repair"]["current_literal_spans"]["budget"], "under twenty thousand dollars")

    def test_failed_repair_stays_blocked_and_audited(self):
        obj, proof, reason, audit, provider = self.extract([proposal(budget=None), RuntimeError("private detail")])
        self.assertFalse(obj.complete)
        self.assertEqual(proof, {})
        self.assertIn("correction request failed", reason)
        self.assertNotIn("private detail", str(audit))
        self.assertEqual(audit["repair"]["status"], "failed")
        self.assertEqual(provider.call_count, 2)

    def test_no_retry_for_unresolved_or_opt_out(self):
        for line in ("Maybe a Ford or Toyota.", "I used to drive a Ford.", "Something nice please."):
            obj, proof, _, audit, provider = self.extract([proposal()], [dict(role="caller", text=line)])
            self.assertFalse(obj.complete)
            self.assertEqual(proof, {})
            provider.assert_called_once()
            self.assertNotIn("repair", audit)
        obj, _, _, audit, provider = self.extract([proposal(intent="opt-out", complete=False)])
        self.assertEqual(obj.intent, "opt-out")
        provider.assert_called_once()
        self.assertNotIn("repair", audit)

    def test_actual_clear_call_with_normalized_proposal_writes_row(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(store, "DB", Path(directory) / "calls.sqlite3"):
                store.init()
                cid = store.start(PHONE, "gemini")
                stages = [
                    agent.Turn(action="budget", make="Ford", body_type="pickup truck"),
                    agent.Turn(action="confirm", make="Ford", body_type="pickup truck", budget="under $20,000"),
                    proposal(budget="under $20,000"),
                ]
                with patch.object(agent, "transcribe", side_effect=[TURNS[1]["text"], TURNS[3]["text"]]) as asr, patch.object(agent, "gemini", side_effect=stages) as provider:
                    wave = audio.wav(bytes(32000))
                    # Mocking the provider here is intentional; the actual
                    # supplied Gemini transcript is reused but no API is billed.
                    for _ in range(2):
                        store.respond(cid, wave)
                    trace = store.respond(cid, end=True)
                self.assertEqual(asr.call_count, 2)
                self.assertEqual(provider.call_count, 3)
                self.assertEqual(trace["gate"], "passed")
                self.assertEqual(trace["row"]["budget"], "under twenty thousand dollars")
                self.assertEqual(trace["proof"]["budget"], 3)
                self.assertEqual(trace["extraction_pipeline"]["proposal"]["budget"], "under $20,000")
                self.assertEqual(trace["extraction_pipeline"]["literalized"]["budget"], trace["row"]["budget"])
