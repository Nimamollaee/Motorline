"""Portable, script-free evaluation report. Read only the four synthetic fixtures."""

import base64
import json
from html import escape as h
from pathlib import Path

from . import audio


def html(path: Path):
    cases = json.loads((path / "traces.json").read_text(encoding="utf-8"))
    first = cases[0]
    passed = sum(not c["failures"] for c in cases)
    label = (
        "Offline rehearsal · No Gemini requests"
        if first["mode"] == "offline"
        else "Gemini via GapGPT"
    )
    rows = []
    for number, c in enumerate(cases, 1):
        pcm = bytearray()
        turns = []
        for t in c["turns"]:
            sec = len(pcm) // 32000
            status = (
                f"<br><small>{h(t['processing'])}</small>"
                if t.get("processing")
                else ""
            )
            change = (t.get("pipeline") or {}).get("schedule_change")
            if change:
                cadence = "Weekly" if change["interval_days"] == 7 else "Daily"
                status += f"<br><small>Schedule updated: {cadence} · Next eligible {h(change['next_call_day'])}</small>"
            turns.append(f"""<div class="turn"><time>{sec // 60}:{sec % 60:02d}</time>
              <b class="{t["role"]}">{h(t["role"].title())}</b><span dir="auto">{h(t["text"])}{status}</span></div>""")
            pcm.extend(audio.read((path / c["case"] / f"{t['seq']}.wav").read_bytes()))
        source = base64.b64encode(audio.wav(pcm)).decode()
        tag = (
            "<strong>PASS</strong>"
            if not c["failures"]
            else '<strong class="bad">FAIL</strong>'
        )
        details = h(json.dumps(c["intent"], indent=2, ensure_ascii=False))
        write = (
            f"<pre>{h(json.dumps(c['row'], indent=2, ensure_ascii=False))}</pre>"
            if c["row"]
            else "<p>No preference row was inserted.</p>"
        )
        reason = h(c["reason"] or "No result")
        audit = c.get("extraction_pipeline") or {}
        diagnostic = ""
        if audit.get("proposal") is not None:
            diagnostic = "<details><summary>Gemini extraction audit</summary><pre>" + h(json.dumps(audit, indent=2, ensure_ascii=False)) + "</pre></details>"
        rows.append(f"""<article id="case{number}">
        <h2>{tag}<small>0{number}</small> {h(c["case"].capitalize().replace("-", " "))}</h2>
        <p>{h(c["phone"])} · {h(c["started"])} · Prompt {h(c["prompt_version"])} · Call {h(c["id"])}</p>
        <audio preload="metadata" controls src="data:audio/wav;base64,{source}"></audio>
        {"".join(turns)}<section><div><h3>Whole-call intent</h3><p>Extraction: {h((c.get("extraction_pipeline") or {}).get("status", "unavailable"))}</p><pre>{details}</pre></div>
        <div><h3>Gate {h(c["gate"] or "unavailable")}</h3><p>{reason}</p><h3>SQLite result</h3>{write}</div></section>{diagnostic}
        <div class="fail">{h(" · ".join(c["failures"]))}</div></article>""")
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Motorline | Four spoken calls</title><style>
    *{{box-sizing:border-box}}body{{font:15px/1.5 system-ui,sans-serif;background:#f4f6fb;color:#20283d;max-width:970px;padding:24px;margin:auto}}
    article{{background:white;padding:26px 30px;border:1px solid #dfe3ef;border-radius:16px;margin:22px 0;break-inside:avoid}}
    h1,h2,h3,p{{margin:0 0 8px}}h1{{font-size:clamp(24px,4vw,36px);letter-spacing:-.04em}}h2{{font-size:22px;letter-spacing:-.03em}}h3{{font-size:15px}}
    strong{{float:right;background:#e1f6ef;color:#116a55;border-radius:8px;padding:5px 12px;font-size:13px}}small,.agent,header{{color:#5144d7}}
    p,time{{color:#626e85;font-size:14px;overflow-wrap:anywhere}}header{{font-weight:700;letter-spacing:.1em;margin:12px 0}}
    .caller{{color:#10785e}}.turn{{display:grid;grid-template-columns:45px 70px 1fr;padding:9px 0}}audio{{width:100%;margin:16px 0 8px}}
    section{{display:grid;grid-template-columns:1fr 1fr;gap:25px;border-top:1px solid #e6e8f1;margin-top:12px;padding-top:20px}}
    section div{{min-width:0}}pre{{background:#f6f7fb;padding:12px;border-radius:9px;font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere}}
    .bad,.fail{{color:#ac3138}}.bad{{background:#ffeeee}}@media(max-width:680px){{section{{grid-template-columns:1fr}}article{{padding:16px}}body{{padding:12px}}.turn{{grid-template-columns:40px 58px 1fr;font-size:14px}}}}
    @media print{{audio{{display:none}}article{{break-before:page}}article:first-of-type{{break-before:auto}}body{{font-size:12px}}}}
    </style><header>MOTORLINE &nbsp; / &nbsp; HW3</header><h1>Daily car-preference calls</h1>
    <p>{label} · {h(first["location"])} · {h(first["engine"])}</p>
    <p><b>{passed} of 4 passed.</b> The daily job opened four simulated calls. Both voices are synthesized. The second call includes overlapping speech.</p>
    {"".join(rows)}<p>Prompt SHA-256 &nbsp; {h(first["digest"])}</p></html>"""
