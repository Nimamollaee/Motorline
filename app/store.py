"""One connection per transaction. Audio, transcript and final write live together."""

import json
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import agent, audio

TZ = ZoneInfo(os.getenv("TZ_NAME", "Asia/Tehran"))
DB = Path(os.getenv("DATA_DIR", "data")) / "calls.sqlite3"
DAILY = os.getenv("DAILY_AT", "10:00")
# One daily job, with a cadence filter per contact. SQLite dates are local
# calendar days in TZ; no UTC or daylight-saving arithmetic is required.
DUE = "(last_day IS NULL OR date(last_day, '+' || interval_days || ' days') <= ?)"
if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", DAILY):
    raise ValueError("DAILY_AT needs HH:MM")


def now():
    return datetime.now(TZ).replace(microsecond=0)


def next_due_day(last_day, interval_days):
    return (date.fromisoformat(last_day) + timedelta(days=interval_days)).isoformat() if last_day else None


class Denied(Exception):
    pass


@contextmanager
def tx(write=False):
    conn = sqlite3.connect(DB, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    finally:
        conn.close()


def init():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with tx() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS contacts(
          id INTEGER PRIMARY KEY, phone TEXT UNIQUE NOT NULL,
          flag TEXT NOT NULL DEFAULT 'eligible' CHECK(flag IN ('eligible','answered','opt-out')),
          last_day TEXT, scenario TEXT,
          interval_days INTEGER NOT NULL DEFAULT 1 CHECK(interval_days IN (1,7)));
        CREATE TABLE IF NOT EXISTS jobs(
          day TEXT PRIMARY KEY, started TEXT NOT NULL, count INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS calls(
          id TEXT PRIMARY KEY, phone TEXT NOT NULL REFERENCES contacts(phone),
          day TEXT NOT NULL, started TEXT NOT NULL, ended TEXT,
          prompt_version TEXT NOT NULL, digest TEXT NOT NULL, engine TEXT NOT NULL,
          mode TEXT NOT NULL, source TEXT NOT NULL, state TEXT NOT NULL,
          action TEXT, intent TEXT, proof TEXT, gate TEXT, reason TEXT, UNIQUE(phone,day));
        CREATE TABLE IF NOT EXISTS turns(
          call_id TEXT REFERENCES calls(id), seq INTEGER, role TEXT, text TEXT, audio BLOB,
          PRIMARY KEY(call_id,seq));
        CREATE TABLE IF NOT EXISTS preferences(
          call_id TEXT PRIMARY KEY REFERENCES calls(id), phone TEXT NOT NULL REFERENCES contacts(phone),
          prompt_version TEXT NOT NULL, intent TEXT CHECK(intent IN ('prefer','none')),
          make TEXT, body_type TEXT, model TEXT, budget TEXT, complete INTEGER NOT NULL CHECK(complete=1),
          CHECK((intent='none' AND coalesce(make,body_type,model,budget) IS NULL)
             OR (intent='prefer' AND coalesce(make,body_type,model) IS NOT NULL)));
        """)
        # Keep previous call recordings and migrate local v2 databases in place.
        for table, field, kind in [
            ("contacts", "interval_days", "INTEGER NOT NULL DEFAULT 1 CHECK(interval_days IN (1,7))"),
            ("calls", "voice", "TEXT DEFAULT 'iris'"),
            ("calls", "last_activity", "TEXT"),
            ("calls", "extraction_pipeline", "TEXT"),
            ("turns", "action", "TEXT"),
            ("turns", "voice", "TEXT"),
            ("turns", "pipeline", "TEXT"),
        ]:
            if field not in {r[1] for r in db.execute(f"PRAGMA table_info({table})")}:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {field} {kind}")
        db.execute("INSERT OR IGNORE INTO contacts(phone) VALUES('+12025550100')")
        # A session interrupted mid-request or running an old prompt cannot
        # safely resume after restart using new instructions.
        stale = db.execute(
            """SELECT calls.id, calls.phone, contacts.flag FROM calls JOIN contacts ON calls.phone=contacts.phone
               WHERE state!='closed' AND (digest!=? OR state='processing')""", (agent.DIGEST,)
        ).fetchall()
        for c in stale:
            opt = c["flag"] == "opt-out"
            db.execute(
                """UPDATE calls SET state='closed', ended=?, gate='blocked', intent=?, proof='{}',
                   action=CASE WHEN ? THEN 'opt-out' ELSE action END,
                   reason='Session interrupted by restart or prompt change' WHERE id=?""",
                (now().isoformat(), agent.Intent(phone=c["phone"], intent="opt-out" if opt else "unclear", complete=False).model_dump_json(), opt, c["id"]),
            )


def valid(phone):
    return isinstance(phone, str) and re.fullmatch(r"\+[1-9][0-9]{7,14}", phone)


def add(phone, scenario=None):
    if not valid(phone):
        raise Denied("Use an international number beginning with +")
    with tx(True) as db:
        if not db.execute(
            "INSERT OR IGNORE INTO contacts(phone,scenario) VALUES(?,?)",
            (phone, scenario),
        ).rowcount:
            raise Denied("Already on list. Existing status preserved.")


def optout(phone):
    with tx(True) as db:
        if not db.execute(
            "UPDATE contacts SET flag='opt-out' WHERE phone=?", (phone,)
        ).rowcount:
            raise Denied("Unknown number")
        db.execute(
            """UPDATE calls SET state='closed', gate='blocked', action='opt-out',
                    ended=?, reason='Removed from call list', intent=?
                    WHERE phone=? AND state IN ('ringing','listening','processing')""",
            (
                now().isoformat(),
                agent.Intent(
                    phone=phone, intent="opt-out", complete=False
                ).model_dump_json(),
                phone,
            ),
        )


def turn(db, cid, seq, role, text, sound, action=None, voice=None, pipeline=None):
    db.execute(
        "INSERT INTO turns(call_id,seq,role,text,audio,action,voice,pipeline) VALUES(?,?,?,?,?,?,?,?)",
        (
            cid,
            seq,
            role,
            text,
            sound,
            action,
            voice,
            json.dumps(pipeline) if pipeline else None,
        ),
    )


def reserve(db, phone, mode, source, stamp, greeting):
    day = stamp.date().isoformat()
    if not valid(phone):
        raise Denied("Missing or invalid number")
    person = db.execute("SELECT * FROM contacts WHERE phone=?", (phone,)).fetchone()
    if not person or person["flag"] != "eligible":
        raise Denied("Not eligible or not listed")
    due = next_due_day(person["last_day"], person["interval_days"])
    if due and due > day:
        raise Denied("Not due until " + due)
    if db.execute("SELECT 1 FROM calls WHERE phone=? AND state!='closed'", (phone,)).fetchone():
        raise Denied("A call is already open for this number")
    cid = uuid.uuid4().hex
    engine = (
        "Vosk + local rules" if mode == "offline" else agent.MODEL + " · audio ASR " + agent.ASR
    )
    try:
        db.execute(
            """INSERT INTO calls(id,phone,day,started,prompt_version,digest,engine,mode,source,state)
                   VALUES(?,?,?,?,?,?,?,?,?,'ringing')""",
            (
                cid,
                phone,
                day,
                stamp.isoformat(),
                agent.VERSION,
                agent.DIGEST,
                engine,
                mode,
                source,
            ),
        )
    except sqlite3.IntegrityError:
        raise Denied("Already called today") from None
    db.execute("UPDATE contacts SET last_day=? WHERE phone=?", (day, phone))
    turn(db, cid, 0, "agent", agent.PROMPT["lines"]["open"], greeting, "open", "iris")
    return cid


def start(phone, mode, source="manual", stamp=None):
    greeting = audio.clip("iris", "open")
    with tx(True) as db:
        return reserve(db, phone, mode, source, stamp or now(), greeting)


def tick(mode, stamp=None, force=False):
    """Catch up after restart. The daily job checks each contact's due date."""
    stamp = stamp or now()
    day = stamp.date().isoformat()
    with tx(True) as db:
        expired = db.execute(
            """SELECT calls.id,calls.phone,contacts.flag FROM calls JOIN contacts ON calls.phone=contacts.phone
                   WHERE state!='closed' AND day<?
                   AND (state='ringing' OR COALESCE(last_activity,started) < ?)""",
            (day, (stamp - timedelta(minutes=45)).isoformat()),
        ).fetchall()
        for c in expired:
            opt = c["flag"] == "opt-out"
            db.execute(
                """UPDATE calls SET state='closed',ended=?,gate='blocked',reason='Session expired',
                   intent=?,proof='{}',action=CASE WHEN ? THEN 'opt-out' ELSE action END WHERE id=?""",
                (stamp.isoformat(), agent.Intent(phone=c["phone"], intent="opt-out" if opt else "unclear", complete=False).model_dump_json(), opt, c["id"]),
            )
        db.execute(
            f"""UPDATE contacts SET flag='eligible' WHERE flag='answered' AND {DUE}
            AND NOT EXISTS (SELECT 1 FROM calls c WHERE c.phone=contacts.phone AND c.state!='closed')""",
            (day,),
        )
        if (not force and stamp.strftime("%H:%M") < DAILY) or db.execute(
            "SELECT 1 FROM jobs WHERE day=?", (day,)
        ).fetchone():
            return []
        rows = db.execute(
            f"""SELECT phone, scenario FROM contacts WHERE flag='eligible' AND {DUE}
            AND NOT EXISTS (SELECT 1 FROM calls c WHERE c.phone=contacts.phone AND c.state!='closed')""",
            (day,),
        ).fetchall()
        greeting = audio.clip("iris", "open")
        items = [
            (reserve(db, r["phone"], mode, "daily", stamp, greeting), r["scenario"])
            for r in rows
        ]
        db.execute(
            "INSERT INTO jobs VALUES(?,?,?)", (day, stamp.isoformat(), len(items))
        )
        return items


def processing_label(audit):
    if audit["asr"] == "local":
        return "Vosk · Offline rules"
    if audit["asr"] == "failed":
        return "Gemini transcription failed · dialogue skipped"
    asr = (
        "Gemini transcribed" if audit.get("asr_endpoint") == "chat.completions/input_audio"
        else "Transcribed"
    ) if audit["asr"] == "ok" else "No speech recognized"
    if audit["gemini"] == "ok":
        return f"{asr} → Gemini replied · {audit['history_entries']} messages"
    return f"{asr} → Gemini {audit['gemini']}"


def trace(cid, sound=False):
    with tx() as db:
        row = db.execute("SELECT * FROM calls WHERE id=?", (cid,)).fetchone()
        if not row:
            raise Denied("Unknown call")
        result = dict(row)
        for k in ("intent", "proof", "extraction_pipeline"):
            result[k] = json.loads(row[k]) if row[k] else None
        cols = "role,text,seq,action,voice,pipeline" + (",audio" if sound else "")
        result["turns"] = [
            dict(t)
            for t in db.execute(
                f"SELECT {cols} FROM turns WHERE call_id=? ORDER BY seq", (cid,)
            )
        ]
        for t in result["turns"]:
            if t["pipeline"]:
                t["pipeline"] = json.loads(t["pipeline"])
                t["processing"] = processing_label(t["pipeline"])
        saved = db.execute(
            "SELECT * FROM preferences WHERE call_id=?", (cid,)
        ).fetchone()
        result["row"] = dict(saved) if saved else None
        return result


def fail(cid, reason):
    with tx(True) as db:
        c = db.execute(
            "SELECT calls.phone, contacts.flag FROM calls JOIN contacts ON calls.phone=contacts.phone WHERE calls.id=?",
            (cid,),
        ).fetchone()
        if not c:
            return
        opt = c["flag"] == "opt-out"
        intent = agent.Intent(phone=c["phone"], intent="opt-out" if opt else "unclear", complete=False)
        db.execute(
            """UPDATE calls SET state='closed',ended=?,gate='blocked',reason=?,intent=?,proof='{}',
                       action=CASE WHEN ? THEN 'opt-out' ELSE action END
                       WHERE id=? AND state!='closed'""",
            (now().isoformat(), reason, intent.model_dump_json(), opt, cid),
        )


def accept(cid, voice):
    c = trace(cid)
    if (
        c["state"] != "ringing"
        or c["digest"] != agent.DIGEST
        or c["day"] != str(now().date())
    ):
        raise Denied("This call is unavailable")
    if voice not in ("iris", "miles"):
        raise Denied("Voice unavailable; choose Iris or Miles")
    line, sound, actual = agent.speak("open", voice)
    with tx(True) as db:
        if not db.execute(
            """UPDATE calls SET state='listening',voice=?,last_activity=? WHERE id=? AND state='ringing'
                        AND phone IN (SELECT phone FROM contacts WHERE flag='eligible')""",
            (voice, now().isoformat(), cid),
        ).rowcount:
            raise Denied("Call no longer available")
        db.execute("UPDATE contacts SET flag='answered' WHERE phone=?", (c["phone"],))
        db.execute(
            "UPDATE turns SET audio=?,text=?,voice=? WHERE call_id=? AND seq=0",
            (sound, line, actual, cid),
        )
    return trace(cid)


def respond(cid, data=None, end=False):
    if data is not None or not end:
        audio.read(data)
    with tx(True) as db:
        result = db.execute(
            """UPDATE calls SET state='processing',last_activity=?
          WHERE id=? AND state IN ('ringing','listening') AND digest=?
          AND (day=? OR state='listening') AND phone IN (SELECT phone FROM contacts WHERE flag!='opt-out')""",
            (now().isoformat(), cid, agent.DIGEST, now().date().isoformat()),
        )
        if not result.rowcount:
            raise Denied("Call unavailable or already handled")
        db.execute(
            """UPDATE contacts SET flag='answered'
          WHERE phone=(SELECT phone FROM calls WHERE id=?)""",
            (cid,),
        )
    try:
        _process(cid, data, end)
    except Exception as exc:
        # Never save raw provider responses, URLs, credentials or stack traces to the dashboard.
        status = getattr(getattr(exc, "response", None), "status_code", None)
        reason = (
            "Processing failed safely: "
            + type(exc).__name__
            + (f" HTTP {status}" if status else "")
        )
        fail(cid, reason)
    return trace(cid)


def _process(cid, data, end):
    c = trace(cid)
    mode, phone = c["mode"], c["phone"]
    history = [{k: t[k] for k in ("role", "text")} for t in c["turns"]]
    if data is not None:
        seq = len(history)
        audit = (
            {"asr": "local", "gemini": "offline"}
            if mode == "offline"
            else {"asr": "pending", "gemini": "pending"}
        )
        try:
            text = agent.transcribe(data, mode, audit)
        except Exception:
            audit.update(asr="failed", gemini="skipped")
            with tx(True) as db:
                if (
                    db.execute("SELECT state FROM calls WHERE id=?", (cid,)).fetchone()[
                        0
                    ]
                    == "processing"
                ):
                    turn(
                        db,
                        cid,
                        seq,
                        "caller",
                        "[transcription failed]",
                        data,
                        pipeline=audit,
                    )
            raise
        history.append(dict(role="caller", text=text))
        with tx(True) as db:
            if (
                db.execute("SELECT state FROM calls WHERE id=?", (cid,)).fetchone()[0]
                != "processing"
            ):
                return
            turn(db, cid, seq, "caller", text, data, pipeline=audit)
            if agent.safety(history) == "opt-out":
                # Commit immediately, before the next network round trip.
                db.execute("UPDATE contacts SET flag='opt-out' WHERE phone=?", (phone,))
        asked = [t["action"] for t in c["turns"] if t["role"] == "agent"]
        action = None
        try:
            action, custom = agent.choose(
                history, mode, asked, False, audit
            )
        finally:
            with tx(True) as db:
                # The only authorized changes are an explicit verified request
                # for this caller. Commit cadence and turn audit atomically,
                # independently of car extraction. A concurrent opt-out wins.
                if action in agent.SCHEDULE_ACTIONS and agent.safety(history) == action:
                    person = db.execute(
                        """SELECT contacts.interval_days, contacts.last_day, contacts.flag, calls.state
                           FROM contacts JOIN calls ON calls.phone=contacts.phone WHERE calls.id=?""",
                        (cid,),
                    ).fetchone()
                    if person and person["flag"] != "opt-out" and person["state"] == "processing":
                        days = agent.SCHEDULE_ACTIONS[action]
                        db.execute("UPDATE contacts SET interval_days=? WHERE phone=? AND flag!='opt-out'", (days, phone))
                        audit["schedule_change"] = {
                            "previous_interval_days": person["interval_days"],
                            "interval_days": days,
                            "next_call_day": next_due_day(person["last_day"], days),
                            "source_seq": seq,
                        }
                db.execute(
                    "UPDATE turns SET pipeline=? WHERE call_id=? AND seq=?",
                    (json.dumps(audit), cid, seq),
                )
        # A buffered answer and hang-up form a single operation. The cadence
        # has already been saved even when the caller says goodbye immediately.
        if (end or (action in agent.SCHEDULE_ACTIONS and agent.said_end(text))) and action not in agent.TERMINAL:
            action, custom = "finish", None
    else:
        action, custom = ("cancel" if end == "cancel" else "finish"), None
    terminal = action in agent.TERMINAL
    # Gemini may also recognize an opt-out beyond the local phrase list.
    if action == "opt-out":
        with tx(True) as db:
            db.execute("UPDATE contacts SET flag='opt-out' WHERE phone=?", (phone,))
    if action == "repeat" and c["turns"][-1]["action"] in (
        "budget",
        "model",
        "body",
        "open",
        "confirm",
        "change",
    ):
        # Replay the exact question, including cloud phrasing, without another TTS request.
        previous = c["turns"][-1]
        with tx() as db:
            output = db.execute(
                "SELECT audio FROM turns WHERE call_id=? AND seq=?",
                (cid, previous["seq"]),
            ).fetchone()[0]
        line, actual = previous["text"], previous["voice"]
    else:
        line, output, actual = agent.speak(action, c["voice"], custom)
    with tx(True) as db:
        if (
            db.execute("SELECT state FROM calls WHERE id=?", (cid,)).fetchone()[0]
            != "processing"
        ):
            return
        turn(db, cid, len(history), "agent", line, output, action, actual)
        db.execute(
            "UPDATE calls SET action=?,state=? WHERE id=?",
            (action, "processing" if terminal else "listening", cid),
        )
    if not terminal:
        return
    history.append(dict(role="agent", text=line))
    extraction = {}
    try:
        intent, proof, reason = agent.extract(history, mode, action, phone, audit=extraction)
    finally:
        with tx(True) as db:
            db.execute(
                "UPDATE calls SET extraction_pipeline=? WHERE id=? AND state='processing'",
                (json.dumps(extraction), cid),
            )
    with tx(True) as db:
        state = db.execute("SELECT state FROM calls WHERE id=?", (cid,)).fetchone()[0]
        if state != "processing":
            return
        person = db.execute("SELECT * FROM contacts WHERE phone=?", (phone,)).fetchone()
        allowed = (
            person
            and person["flag"] == "answered"
            and person["last_day"] == c["day"]
            and intent.complete
            and intent.intent in ("prefer", "none")
        )
        if intent.intent == "opt-out":
            db.execute("UPDATE contacts SET flag='opt-out' WHERE phone=?", (phone,))
        if allowed:
            db.execute(
                "INSERT INTO preferences VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    cid,
                    phone,
                    c["prompt_version"],
                    intent.intent,
                    intent.make,
                    intent.body_type,
                    intent.model,
                    intent.budget,
                    intent.complete,
                ),
            )
        elif intent.complete:
            reason = "Eligibility changed before write"
        db.execute(
            """UPDATE calls SET state='closed', ended=?, intent=?, proof=?,gate=?,reason=?
                    WHERE id=?""",
            (
                now().isoformat(),
                intent.model_dump_json(),
                json.dumps(proof),
                "passed" if allowed else "blocked",
                reason,
                cid,
            ),
        )


def overview():
    with tx() as db:
        today = now().date().isoformat()
        active = {r["phone"] for r in db.execute("SELECT phone FROM calls WHERE state!='closed'")}
        contacts = []
        for r in db.execute("SELECT * FROM contacts ORDER BY id"):
            person = dict(r)
            due = next_due_day(person["last_day"], person["interval_days"])
            person["next_call_day"] = None if person["flag"] == "opt-out" else (due or today)
            person["can_start"] = (
                person["flag"] == "eligible" and (due is None or due <= today)
                and person["phone"] not in active
            )
            contacts.append(person)
        return dict(
            contacts=contacts,
            calls=[
                dict(r)
                for r in db.execute("""SELECT id,phone,started,state,source,gate,action,
                        prompt_version FROM calls ORDER BY rowid DESC LIMIT 200""")
            ],
            jobs=[
                dict(r)
                for r in db.execute("SELECT * FROM jobs ORDER BY day DESC LIMIT 7")
            ],
        )
