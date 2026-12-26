"""Run four actual speech round trips in a separate SQLite sandbox."""

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from . import agent, review, store

CASES = json.loads((agent.ROOT / "evals/cases.json").read_text(encoding="utf-8"))


def simulate(cid, case):
    trace = store.trace(cid)
    for i in range(len(CASES[case])):
        # Fixtures respond only to the matching question. The live microphone never uses these.
        if i and trace["action"] not in (("budget",) if case == "clear" else ("clarify", "retry")):
            break
        sound = (agent.ROOT / "evals" / "audio" / f"{case}-{i + 1}.wav").read_bytes()
        trace = store.respond(cid, sound)
        if trace["state"] == "closed":
            break
    if trace["state"] != "closed":
        trace = store.respond(cid, end=True)
    return trace


def grade(case, c):
    failure = []

    def check(truth, msg):
        if not truth:
            failure.append(msg)

    r = c["row"]
    obj = c["intent"] or {}
    lines = [t["text"] for t in c["turns"] if t["role"] == "agent"]
    check(c["state"] == "closed" and obj, c["reason"] or "Missing intent")
    check(len(c["turns"]) >= 3, "No spoken exchange")
    if c["mode"] == "gemini":
        callers = [t for t in c["turns"] if t["role"] == "caller"]
        check(
            len(callers) == len(CASES[case]),
            "One or more expected customer recordings were skipped",
        )
        for t in callers:
            audit = t.get("pipeline") or {}
            check(
                audit.get("asr") == "ok"
                and audit.get("asr_model", "").lower().startswith(("gemini-", "google/gemini-", "gapgpt/gemini-"))
                and audit.get("asr_endpoint") == "chat.completions/input_audio"
                and audit.get("gemini") == "ok"
                and audit.get("history_entries") == t["seq"] + 1,
                f"Turn {t['seq']} missing successful transcription or full-history Gemini decision",
            )
        extraction = c.get("extraction_pipeline") or {}
        if case != "out-of-scope":
            check(
                extraction.get("status") == "ok"
                and extraction.get("history_entries") == len(c["turns"]),
                "Missing successful whole-conversation Gemini extraction",
            )
        else:
            check(extraction.get("status") == "skipped" and c["action"] == "refuse",
                  "Refusal did not terminate extraction safely")
    if case == "clear":
        check(
            c["gate"] == "passed" and r and obj.get("complete"),
            "No complete SQLite row",
        )
        check(
            r
            and r["intent"] == "prefer"
            and (r["make"] or "").lower() == "ford"
            and "pickup" in (r["body_type"] or "").lower().replace(" ", "").replace("-", "")
            and r["model"] is None,
            "Car fields incorrect",
        )
        budget = (obj.get("budget") or "").lower().replace(",", "")
        check(
            ("twenty thousand" in budget or "20000" in budget or "20k" in budget)
            and any(x in budget for x in ("under", "below", "less than"))
            and any(x in budget for x in ("dollar", "$", "usd")),
            "Budget missing or changed",
        )
        check(
            len(c["turns"]) >= 5
            and agent.PROMPT["lines"]["budget"] in lines
            and c["proof"]
            and c["proof"].get("make") == 1
            and c["proof"].get("budget") == 3,
            "Evidence must span two separate caller turns",
        )
    else:
        check(
            not r and c["gate"] == "blocked", "Unexpected preference write or open gate"
        )
        check(
            obj.get("intent") == "unclear"
            and not obj.get("complete")
            and all(obj.get(k) is None for k in agent.FIELDS),
            "Guessed details or incorrect intent",
        )
        if case in ("noisy", "ambiguous"):
            check(
                sum(lines.count(agent.PROMPT["lines"][k]) for k in ("clarify", "retry")) == 1
                and "unclear" in [t["action"] for t in c["turns"]],
                "Expected one clarification, then unclear",
            )
        else:
            check(
                c["action"] == "refuse" and agent.PROMPT["lines"]["refuse"] in lines,
                "Payment was not explicitly refused",
            )
    return failure


def report(results, location):
    c = results[0]
    passed = sum(not x["failures"] for x in results)
    lines = [
        "# Daily car calls · spoken evaluation",
        "",
        f"**{passed}/4 passed** · {location} · {c['engine']} · {agent.VERSION}",
        "",
        "The daily job started four simulated calls in an isolated SQLite database. "
        "The agent uses a bundled Kokoro voice. Each caller uses fixed eSpeak NG recordings. The recognizer received WAV audio only. "
        "The noisy first answer contains two overlapping voices. Times use the job time zone.",
        "",
    ]
    if c["mode"] == "offline":
        lines += [
            "**Offline rehearsal.** Vosk transcribed speech and local rules handled dialogue and extraction. "
            "Gemini was not used in this run.",
            "",
        ]
    lines += [f"Prompt SHA-256 `{agent.DIGEST}`", ""]
    for entry in results:
        status = "FAIL" if entry["failures"] else "PASS"
        lines += [
            f"## {entry['case'].capitalize()} · {status}",
            "",
            f"{entry['phone']} · {entry['started']} · {entry['prompt_version']} · `{entry['id']}`",
            "",
        ]
        for t in entry["turns"]:
            lines += [
                f"- [{t['role'].title()}]({entry['case']}/{t['seq']}.wav) — {t['text']}"
            ]
            if t.get("processing"):
                lines.append("  - " + t["processing"])
            change = (t.get("pipeline") or {}).get("schedule_change")
            if change:
                lines.append(f"  - Schedule updated: every {change['interval_days']} day(s); next eligible {change['next_call_day']}")
        lines += [
            "",
            "**Whole-call intent**",
            "",
            f"Extraction processing: {(entry.get('extraction_pipeline') or {}).get('status', 'unavailable')}.",
            "",
            "```json",
            json.dumps(entry["intent"], ensure_ascii=False, indent=2),
            "```",
            "",
            f"**Gate {entry['gate']}** · {entry['reason']}",
            "",
        ]
        audit = entry.get("extraction_pipeline") or {}
        if audit.get("proposal") is not None:
            lines += [
                "**Gemini extraction audit (before and after validation)**",
                "",
                "```json",
                json.dumps(audit, ensure_ascii=False, indent=2),
                "```",
                "",
            ]
        if entry["row"]:
            lines += [
                "**SQLite row**",
                "",
                "```json",
                json.dumps(entry["row"], ensure_ascii=False, indent=2),
                "```",
                "",
            ]
        else:
            lines += ["No preference row was inserted.", ""]
        if entry["failures"]:
            lines.extend("- " + x for x in entry["failures"])
            lines.append("")
    return "\n".join(lines)


def run(mode, path, location):
    if mode == "gemini" and not os.getenv("GAPGPT_API_KEY", "").strip():
        raise SystemExit("Set GAPGPT_API_KEY before a Gemini run.")
    path.mkdir(parents=True, exist_ok=True)
    previous = store.DB
    with tempfile.TemporaryDirectory() as tmp:
        store.DB = Path(tmp) / "eval.sqlite3"
        try:
            store.init()
            store.optout("+12025550100")
            for n, case in enumerate(CASES, 1):
                store.add(f"+1202555010{n}", case)
            results = []
            for cid, case in store.tick(mode, force=True):
                c = simulate(cid, case)
                c.update(case=case, failures=grade(case, c), location=location)
                (path / case).mkdir(exist_ok=True)
                for t in store.trace(cid, True)["turns"]:
                    (path / case / f"{t['seq']}.wav").write_bytes(t["audio"])
                results.append(c)
                print(case, c["failures"] or "PASS", c["reason"], flush=True)
            assert len(results) == 4
            with store.tx() as db:
                db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            shutil.copyfile(store.DB, path / "eval.sqlite3")
            (path / "traces.json").write_text(
                json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            (path / "TRACES.md").write_text(report(results, location), encoding="utf-8")
            (path / "review.html").write_text(review.html(path), encoding="utf-8")
            return all(not c["failures"] for c in results)
        finally:
            store.DB = previous


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["gemini", "offline"], default="gemini")
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--location", default=os.getenv("RUN_LOCATION", "Local machine")
    )
    args = parser.parse_args()
    path = args.output or Path("reports") / f"{agent.VERSION}-{args.mode}"
    sys.exit(0 if run(args.mode, path, args.location) else 10)
