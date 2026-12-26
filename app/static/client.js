"use strict";
const $ = (s) => document.querySelector(s),
  content = $("#content"),
  notice = $("#notice");
const names = {
  clear: "Clear",
  noisy: "Noisy",
  ambiguous: "Ambiguous",
  "out-of-scope": "Out of scope",
};
const paths = {
  check: "M5 12l4 4L19 6",
  close: "M6 6l12 12M6 18L18 6",
  clear: "M4 10v4m4-8v12m4-15v18m4-14v10m4-7v4",
  noisy: "M3 9v6m4-11v16m5-12v8m5-10v12m4-8v4",
  ambiguous: "M8 8a4 4 0 1 1 6 3.5Q12 13 12 15M12 19h.1",
  "out-of-scope": "M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M6 6l12 12",
  down: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  replay: "M3 11a9 9 0 1 1 2 7M3 4v7h7",
  play: "M7 4l12 8-12 8z",
  pause: "M8 5v14m8-14v14",
  caller: "M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21a8 7 0 0 1 16 0",
  agent: "M5 10v4m5-9v14m5-11v8m5-6v4",
  shield: "M12 2l9 4v6q-1 6-9 10Q4 18 3 12V6zM8 12l3 3 5-6",
  mic: "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v4",
  phone: "M4 3h4l2 5-3 3q2 4 6 6l3-3 5 2v4Q5 22 3 5z",
  clock: "M12 7v5l3 2M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0",
};
const icon = (k, n = 17) =>
  `<svg aria-hidden="true" width="${n}" height="${n}" viewBox="0 0 24 24" fill="${k === "play" ? "currentColor" : "none"}" stroke="currentColor" stroke-width="${k === "pause" ? 4 : 1.9}" stroke-linejoin="round" stroke-linecap="round"><path d="${paths[k]}"/></svg>`;
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (x) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        x
      ],
  );
const tag = (s, cls = "") => `<span class="pill ${cls}">${esc(s)}</span>`;
const fmt = (t) =>
  Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
let state,
  tab = "liveTab",
  selected = "",
  current,
  player = new Audio(),
  records = [],
  offsets = [],
  active = 0,
  revision = 0,
  busy = false;
async function api(url, body) {
  const opts =
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "X-Motorline": "1",
            "Content-Type":
              body instanceof Blob ? "audio/wav" : "application/json",
          },
          body: body instanceof Blob ? body : JSON.stringify(body),
        };
  const r = await fetch("/api/" + url, opts);
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw Error(
      typeof e.detail === "string"
        ? e.detail
        : "Request failed (" + r.status + ")",
    );
  }
  return r.json();
}
function message(e) {
  notice.textContent = e.message || String(e);
}
window.addEventListener("unhandledrejection", (e) => message(e.reason));
async function refresh(next = tab, id = selected) {
  if (busy) return;
  const rev = ++revision;
  player.pause();
  notice.textContent = "";
  const data = await api("state");
  if (rev !== revision) return;
  state = data;
  tab = next;
  selected = id;
  $("#engine").textContent =
    state.mode === "offline" ? "Offline · Vosk" : "Gemini · GapGPT";
  $("#engine").className = state.mode === "offline" ? "" : "online";
  $("#schedule").innerHTML =
    icon("clock", 14) +
    " Daily at " +
    esc(state.schedule + " · " + state.zone) +
    " &nbsp; / &nbsp; Prompt " +
    esc(state.version);
  document
    .querySelectorAll("nav button")
    .forEach((b) => b.classList.toggle("current", b.id === tab));
  if (tab === "liveTab") return renderStudio(id);
  const samples = tab === "samples",
    people = tab === "people",
    demo = state.cases[0];
  $("#title").textContent = people
    ? "Call list"
    : samples
      ? "Voice evaluations"
      : "Daily calls";
  $("#subtitle").textContent = people
    ? "Only contacts due on their chosen schedule can receive a simulated call."
    : samples
      ? demo
        ? demo.location + " · " + demo.engine + " · " + demo.prompt_version
        : "Run the spoken cases to begin."
      : "Answer a simulated call with your microphone or review a past conversation.";
  $("#actions").innerHTML = people
    ? `<form id="add"><input required type="tel" aria-label="International number" pattern="\\+[1-9][0-9]{7,14}" placeholder="+12025550109"><button class="btn primary">Add number</button></form>`
    : samples
      ? `${demo ? `<a href="/review" download="Motorline-report.html" class="btn">${icon("down")} Report</a>` : ""}<button class="btn primary" id="run" ${state.running ? "disabled" : ""}>${icon("replay")} ${state.running ? "Running calls…" : "Run four cases"}</button>`
      : `<button class="btn" data-tab="calls">${icon("replay")} Refresh</button><button class="btn primary" data-tab="people">${icon("phone")} Call list</button>`;
  if (people) {
    renderPeople();
    return;
  }
  const items = samples ? state.cases : state.calls;
  if (!items.length) {
    content.innerHTML =
      '<div class="panel empty">No calls yet. ' +
      (samples
        ? "Run the evaluation above."
        : "Open the call list to start a simulation.") +
      "</div>";
    return;
  }
  const c = items.find((a) => a.id === selected) || items[0];
  selected = c.id;
  current = samples ? c : await api("call/" + c.id);
  if (rev !== revision) return;
  const passed = items.filter((a) => !a.failures?.length).length;
  content.innerHTML = `<div class="layout"><aside class="panel cases">
 <div class="head between"><h2>${samples ? "Test cases" : "History"}</h2>${samples ? tag(passed + " / " + items.length + " passed", passed === items.length ? "good" : "amber") : tag(items.length)}</div>
 <div class="list">${items.map((a) => `<button class="item ${a.id === selected ? "selected" : ""}" data-id="${a.id}"><span class="icon">${icon(a.case || "phone", 20)}</span><span><b>${esc(names[a.case] || a.phone)}</b><small>${esc(samples ? a.phone : a.started.slice(5, 16).replace("T", " ") + " · " + a.state)}</small></span>${samples ? `<span class="push ${a.failures.length ? "danger" : "tick"}">${icon(a.failures.length ? "close" : "check", 17)}</span>` : ""}</button>`).join("")}</div>
 <div class="strip">${samples ? "Each case starts with synthesized speech. Select a turn to replay its audio." : "Scheduled and manual calls share the same per-contact cadence."}</div></aside>
 <article class="panel" id="transcript"></article><aside class="panel" id="result"></aside></div>`;
  await renderCall(current);
  const list = $(".list"),
    btn = $(".selected");
  if (btn) {
    list.scrollLeft = btn.offsetLeft - list.offsetLeft - 9;
    list.scrollTop = btn.offsetTop - list.offsetTop - 9;
  }
  if (samples && demo.mode !== state.mode)
    message(
      "Showing the included offline rehearsal. Run four cases to evaluate the configured Gemini model.",
    );
}
function renderPeople() {
  content.innerHTML = `<div class="panel table"><table><thead><tr><th>ID</th><th>Number</th><th>Status</th><th>Last call</th><th>Schedule</th><th>Channel</th><th>Actions</th></tr></thead><tbody>
 ${state.contacts
   .map((p) => {
     const open = state.calls.find(
       (c) => c.phone === p.phone && c.state !== "closed",
     );
     return `<tr><td>${p.id}</td><td>${esc(p.phone)}</td><td>${tag(p.flag, p.flag === "eligible" ? "good" : p.flag === "answered" ? "violet" : "bad")}</td><td>${esc(p.last_day || "—")}</td><td>${p.flag === "opt-out" ? "Never" : `<b>${p.interval_days === 7 ? "Weekly" : "Daily"}</b><br><span class="caption">Next eligible: ${esc(p.next_call_day || "—")}</span>`}</td><td>${esc(p.scenario || "Microphone")}</td><td><div class="row">
 ${open ? `<button class="link" data-open="${open.id}">Open call</button>` : p.can_start ? `<button class="link" data-call="${p.phone}">Start call</button>` : ""}
 ${p.flag !== "opt-out" ? `<button class="danger" data-stop="${p.phone}">Opt out</button>` : "No further calls"}</div></td></tr>`;
   })
   .join("")}</tbody></table></div>
 <div class="panel body job"><h2>Daily job history</h2>${state.jobs.map((j) => `<p>${esc(j.started.replace("T", " "))} · ${j.count} calls started</p>`).join("") || "<p>Waiting for the first scheduled run.</p>"}</div>`;
  $("#add").onsubmit = async (e) => {
    e.preventDefault();
    await api("contacts", { phone: $("#add input").value.trim() });
    await refresh();
  };
}
function pipelineStatus(t) {
  if (!t.processing) return "";
  const a = t.pipeline;
  const css =
    a.gemini === "ok" && a.asr === "ok"
      ? "ok"
      : a.gemini === "offline"
        ? ""
        : "warning";
  const details = [
    a.asr_model,
    a.asr_endpoint,
    a.asr_prompt_version ? "ASR prompt " + a.asr_prompt_version : "",
    a.asr_response_id,
    a.asr_ms != null ? a.asr_ms + " ms" : "",
    a.gemini_model,
    a.gemini_ms != null ? a.gemini_ms + " ms" : "",
    a.proposed_action ? "Proposed " + a.proposed_action : "",
    a.response_id,
  ]
    .filter(Boolean)
    .join(" · ");
  const schedule = a.schedule_change;
  const cadence = schedule && (schedule.interval_days === 7 ? "Weekly" : "Daily");
  return `<span class="pipeline ${css}" title="${esc(details)}">${esc(t.processing)}</span>${schedule ? `<br><span class="pipeline ok">Schedule updated: ${cadence} · Next eligible ${esc(schedule.next_call_day)}</span>` : ""}`;
}
function renderCall(c) {
  const live = c.state === "listening" || c.state === "ringing",
    obj = c.intent || {},
    saved = !!c.row;
  $("#transcript").innerHTML =
    `<div class="head between"><div><h2>Conversation</h2><span class="caption">${esc(c.phone)} · ${esc(c.started.slice(0, 16).replace("T", " "))}</span></div>${tag(c.prompt_version, "violet")}</div>
 <div class="playbar"><button class="play" id="play" aria-label="Play or pause call">${icon("play")}</button><canvas aria-label="Audio waveform"></canvas><span id="time">0:00</span></div>
 <div class="turns">${c.turns.map((t) => `<button class="utter" data-seq="${t.seq}"><span class="icon ${t.role}">${icon(t.role)}</span><span class="text"><b>${t.role === "caller" ? "Caller" : t.voice ? "Agent · " + esc(t.voice) : "Agent"}</b><small id="t${t.seq}"></small><p dir="auto">${esc(t.text)}</p>${pipelineStatus(t)}</span><span class="start">${icon("play", 15)}</span></button>`).join("")}</div>
 ${live ? `<div class="live"><button class="btn primary" data-open="${c.id}">${icon("mic")} Open live call</button></div>` : ""}
 <div class="strip">Call ID &nbsp; ${esc(c.id)}</div>`;
  $("#result").innerHTML =
    `<div class="head between"><h2>Call outcome</h2>${tag(saved ? "1 row saved" : c.state === "closed" ? "No write" : c.state, saved ? "good" : "")}</div><div class="body">
 <div class="gate ${saved ? "good" : c.gate ? "amber" : "violet"}">${icon("shield", 22)}<div><h3>${c.gate ? "Gate " + esc(c.gate) : "In progress"}</h3><p>${esc(c.reason || "Waiting for the conversation to end.")}</p></div></div>
 ${c.failures?.length ? `<p class="danger">${esc(c.failures.join(" · "))}</p>` : ""}
 <div class="label">Extracted intent</div>${c.extraction_pipeline ? `<p class="caption" title="${esc(JSON.stringify(c.extraction_pipeline))}">Extraction · ${esc(c.extraction_pipeline.status)}${c.extraction_pipeline.history_entries ? " · " + esc(c.extraction_pipeline.history_entries) + " messages" : ""}</p>` : ""}<div class="fields">
 ${Object.entries({
   phone: "Phone",
   intent: "Intent",
   make: "Make",
   body_type: "Body type",
   model: "Model",
   budget: "Budget",
   complete: "Complete",
 })
   .map(([k, label]) => {
     let v = esc(obj[k] ?? "—"),
       seq = c.proof?.[k];
     return `<div class="field"><span class="muted">${label}</span><div>${seq != null ? `<button class="evidence" title="Play supporting evidence" data-seq="${seq}">${v}${icon("play", 11)}</button>` : v}</div></div>`;
   })
   .join("")}</div>
 ${c.extraction_pipeline?.proposal ? `<details class="sql"><summary>Gemini extraction audit</summary><pre>${esc(JSON.stringify(c.extraction_pipeline, null, 2))}</pre></details>` : ""}
 <details class="sql"><summary>${saved ? "View SQLite row" : "View trace JSON"}</summary><pre>${esc(JSON.stringify(c.row || c, null, 2))}</pre></details>
 </div><div class="strip"><b>${esc(c.engine)}</b><br>${saved ? "Select a purple field to hear the caller’s evidence." : "Only complete, verified answers can pass the gate."}</div>`;
  return loadAudio(c, revision);
}
let levels = [],
  duration = 0;
async function loadAudio(c, rev) {
  records = [];
  offsets = [];
  duration = 0;
  active = 0;
  levels = [];
  $("#play").disabled = true;
  const files = await Promise.all(
    c.turns.map(async (t) => {
      const r = await fetch(
        "/api/" + (c.case ? "sample/" + c.case : "audio/" + c.id) + "/" + t.seq,
      );
      if (!r.ok) throw Error("Recording unavailable");
      return await r.arrayBuffer();
    }),
  );
  if (rev !== revision) return;
  for (const f of files) {
    const pcm = new Int16Array(f, 44);
    offsets.push(duration);
    $("#t" + records.length).textContent = fmt(duration);
    duration += pcm.length / 16000;
    records.push(new Blob([f], { type: "audio/wav" }));
    for (let k = 0; k < pcm.length; k += 400) {
      let m = 0;
      for (let i = k; i < Math.min(k + 400, pcm.length); i += 3)
        m = Math.max(m, Math.abs(pcm[i]));
      levels.push(Math.sqrt(m / 32768));
    }
  }
  $("#play").disabled = false;
  paint(0);
}
function paint(pos) {
  const el = $("canvas");
  if (!el || !duration) return;
  const ctx = el.getContext("2d"),
    n = Math.floor(el.clientWidth / 4);
  el.width = el.clientWidth * 2;
  el.height = 76;
  for (let i = 0; i < n; i++) {
    let h =
      6 +
      Math.max(
        0,
        ...levels.slice(
          Math.floor((i * levels.length) / n),
          Math.floor(((i + 1) * levels.length) / n),
        ),
      ) *
        64;
    ctx.fillStyle = i / n < pos / duration ? "#5345df" : "#aea8ed";
    ctx.fillRect(i * 8, (76 - h) / 2, 4, h);
  }
  $("#time").textContent = fmt(pos) + " / " + fmt(duration);
}
let url = "",
  single = false;
function play(i, one = false, seek = 0) {
  if (!records[i]) return;
  player.pause();
  if (url) URL.revokeObjectURL(url);
  active = i;
  single = one;
  url = URL.createObjectURL(records[i]);
  player.src = url;
  player.currentTime = seek;
  player.play().catch(() => message("Select play to hear the recording."));
}
function mark(playing) {
  if (!$("#play")) return;
  $("#play").innerHTML = icon(playing ? "pause" : "play");
  document
    .querySelectorAll(".utter")
    .forEach((el, i) =>
      el.classList.toggle("speaking", playing && i === active),
    );
}
player.onplay = () => mark(true);
player.onpause = () => mark(false);
player.ontimeupdate = () => paint((offsets[active] || 0) + player.currentTime);
player.onended = () => {
  if (!single && active + 1 < records.length) play(active + 1);
  else {
    active = 0;
    single = false;
    mark(false);
  }
};
window.onresize = () => paint((offsets[active] || 0) + player.currentTime);

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button,canvas");
  if (!b || busy) return;

  const d = b.dataset;
  if (b.closest("nav") || d.tab) return refresh(d.tab || b.id, "");
  if (d.id) return refresh(tab, d.id);
  if (d.open) {
    return refresh("liveTab", d.open);
  }
  if (d.call) {
    const r = await api("start", { phone: d.call });
    return refresh("liveTab", r.id);
  }
  if (d.stop && confirm("Permanently opt out " + d.stop + "?")) {
    await api("optout", { phone: d.stop });
    return refresh();
  }
  if (d.seq != null) return play(Number(d.seq), true);
  if (b.tagName === "CANVAS" && duration) {
    const at = (e.offsetX / b.clientWidth) * duration,
      i = Math.max(
        0,
        offsets.findLastIndex((o) => o <= at),
      );
    return play(i, false, at - offsets[i]);
  }
  if (b.id === "play") {
    if (!player.paused) return player.pause();
    if (
      player.currentTime &&
      !player.ended &&
      records.length &&
      b.dataset.rev === String(revision)
    ) {
      single = false;
      return player.play();
    }
    b.dataset.rev = revision;
    return play(0);
  }

  if (b.id === "run") {
    if (
      state.mode === "gemini" &&
      !confirm(
        "Send four synthetic conversations to GapGPT? This uses API credit.",
      )
    )
      return;
    b.disabled = true;
    await api("evaluate", {});
    await refresh("samples", "");
  }
});
setInterval(async () => {
  if (busy || !state || tab === "liveTab") return;
  if (state.running) {
    const next = await api("state");
    if (!next.running) await refresh(tab, "");
  } else if (tab === "calls" && current?.state === "processing")
    await refresh();
}, 2500);
window.addEventListener("DOMContentLoaded", () => refresh());
