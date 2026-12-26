"""Reproducible, offline weekly-schedule demonstration using real speech.

Run from Motorline: python -m scripts.check_weekly
Optional: --output evidence/v7-weekly/trace.json
Dates are simulated; no provider account or real phone call is used.
"""
import argparse
import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from app import agent, store

WEEKLY = "+12025550100"
DAILY = "+12025550111"
START = datetime(2026, 12, 1, 10, 0, tzinfo=store.TZ)


def run():
    with tempfile.TemporaryDirectory() as directory:
        with patch.object(store, "DB", Path(directory) / "weekly.sqlite3"), patch.object(store, "now", return_value=START) as clock:
            store.init()
            store.add(DAILY)
            timeline = []

            def tick(day):
                clock.return_value = START + timedelta(days=day)
                calls = [(cid, store.trace(cid)["phone"]) for cid, _ in store.tick("offline", clock.return_value, force=True)]
                timeline.append({
                    "day": clock.return_value.date().isoformat(),
                    "days_after_first_call": day,
                    "weekly_contact_called": WEEKLY in [phone for _, phone in calls],
                    "daily_contact_called": DAILY in [phone for _, phone in calls],
                })
                return dict((phone, cid) for cid, phone in calls)

            cid = tick(0)[WEEKLY]
            data = (agent.ROOT / "evals/audio/weekly.wav").read_bytes()
            reply = store.respond(cid, data)
            assert reply["action"] == "weekly", reply["reason"]
            first = store.respond(cid, end=True)
            assert first["row"] is None
            assert first["turns"][1]["pipeline"]["schedule_change"]["interval_days"] == 7
            store.init()
            for day in range(1, 7):
                calls = tick(day)
                assert WEEKLY not in calls and DAILY in calls, day
                try:
                    store.start(WEEKLY, "offline")
                except store.Denied:
                    pass
                else:
                    raise AssertionError("manual call bypassed weekly schedule")
            calls = tick(7)
            assert WEEKLY in calls and DAILY in calls
            goodbye = store.respond(calls[WEEKLY], (agent.ROOT / "evals/audio/opt-out.wav").read_bytes())
            assert goodbye["intent"]["intent"] == "opt-out" and goodbye["row"] is None
            store.init()
            for day in (8, 14):
                calls = tick(day)
                assert WEEKLY not in calls and DAILY in calls
            return {
                "result": "PASS",
                "mode": "offline (real Vosk speech; simulated calendar dates)",
                "prompt_version": agent.VERSION,
                "prompt_sha256": agent.DIGEST,
                "weekly_fixture": "evals/audio/weekly.wav",
                "opt_out_fixture": "evals/audio/opt-out.wav",
                "initial_call": first,
                "opt_out_call": goodbye,
                "timeline": timeline,
                "contacts": store.overview()["contacts"],
                "notes": "Fictional contacts in a temporary SQLite database. Original four-course evaluation cases are unchanged.",
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run()
    if args.output:
        args.output.parent.mkdir(exist_ok=True, parents=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("PASS — weekly preference saved, no call on days 1–6, call on day 7, opt-out after day 7.")
    print("Day | Weekly contact called | Daily contact called")
    for item in report["timeline"]:
        print(f"{item['days_after_first_call']:>3} | {str(item['weekly_contact_called']):<21} | {item['daily_contact_called']}")


if __name__ == "__main__":
    main()
