"use strict";
function makeWav(data) {
  const bytes = new ArrayBuffer(44 + 2 * data.length),
    v = new DataView(bytes);
  const str = (i, s) =>
    [...s].forEach((ch, j) => v.setUint8(i + j, ch.charCodeAt(0)));
  str(0, "RIFF");
  v.setUint32(4, bytes.byteLength - 8, true);
  str(8, "WAVEfmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, 16000, true);
  v.setUint32(28, 32000, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  str(36, "data");
  v.setUint32(40, 2 * data.length, true);
  data.forEach((f, i) =>
    v.setInt16(44 + 2 * i, Math.max(-1, Math.min(f, 1)) * 32767, true),
  );
  return new Blob([bytes], { type: "audio/wav" });
}

const voices = { iris: "Iris", miles: "Miles", coral: "Coral" };
let chosenVoice = "iris",
  session;
function renderStudio(id) {
  const who = state.contacts.filter((p) => !p.scenario && p.flag !== "opt-out");
  const choices = who
    .map((p) => ({
      p,
      call: state.calls.find(
        (c) =>
          c.phone === p.phone &&
          ["ringing", "listening"].includes(c.state) &&
          c.prompt_version === state.version,
      ),
    }))
    .filter(
      ({ p, call }) =>
        call || p.can_start,
    );
  choices.sort(
    (a, b) =>
      Number(b.call?.id === id) - Number(a.call?.id === id) ||
      Number(!!b.call) - Number(!!a.call),
  );
  const live = state.mode === "gemini";
  if (chosenVoice === "coral") chosenVoice = "iris";
  $("#title").textContent = "Live call";
  $("#subtitle").textContent =
    "Answer as the driver using your laptop microphone.";
  $("#actions").innerHTML =
    `<button class="btn" id="newTest">+ New test number</button>`;
  content.innerHTML = `<div class="studio">
    <article class="panel stage" id="stage">
      <div class="between stage-head"><span class="row">${icon("phone")} Simulated call</span><span id="clock">00:00</span></div>
      <div class="center">
        <div class="orb" aria-hidden="true">${[14, 27, 45, 22, 56, 36, 19].map((h, i) => `<i style="height:${h}px;animation-delay:-${i * 0.28}s"></i>`).join("")}</div>
        <h2 id="phase" role="status">Ready to talk</h2><p id="guide"></p>
        <div id="meter" aria-hidden="true"><div></div></div>
      </div>
      <div id="controls"></div>
    </article>
    <article class="panel" id="studioSide">
      <div class="head between"><h2>Call setup</h2>${tag(state.version, "violet")}</div>
      <div class="setup">
      <label class="between" for="number"><b>Test number</b><span id="status"></span></label>
      <select id="number" ${choices.length ? "" : "disabled"}>${choices.map(({ p, call }, i) => `<option value="${i}">${esc(p.phone)} · ${call ? (call.state === "ringing" ? "Incoming call" : "Resume call") : "Eligible"}</option>`).join("") || "<option>No available numbers</option>"}</select>
      <div id="voiceBox">
      <b>Interviewer voice</b>
      <div class="voice-list">${Object.keys(voices)
        .filter((k) => k !== "coral")
        .map(
          (k) =>
            `<div class="voice"><button class="choose" data-voice="${k}" aria-pressed="false"><span class="radio"></span><span><b>${voices[k]}</b><small>${{ iris: "Warm · Bundled", miles: "Deep · Bundled", coral: "Cloud · Paid" }[k]}</small></span></button>${k === "coral" ? "" : `<button class="preview" aria-label="Preview ${voices[k]}" title="Preview ${voices[k]}" id="${k}">${icon("play", 14)}</button>`}</div>`,
        )
        .join("")}</div></div>
      <label class="row switch"><input id="auto" type="checkbox" checked><span><b>Hands-free</b><small>Send each answer after a pause. Switch off to send manually.</small></span></label>
      <div class="info" id="privacy"></div></div>
    </article></div>`;
  function show() {
    const opt = choices[Number($("#number").value)],
      resume = opt?.call?.state === "listening";
    $("#voiceBox").hidden = !!resume;
    $("#status").innerHTML = opt
      ? tag(opt.call ? (resume ? "In progress" : "Ringing") : "On list", "good")
      : "";
    $("#phase").textContent = opt
      ? resume
        ? "Ready to resume"
        : opt.call
          ? "Incoming call"
          : "Ready to talk"
      : "No calls waiting";
    $("#guide").textContent = opt
      ? "Speak after the greeting. Say “call me weekly” to change future calls, or “goodbye” to finish."
      : "Add a new fictional number to try another conversation today.";
    $("#controls").innerHTML =
      `<button class="btn primary" id="join">${icon("phone", 19)} ${opt ? (resume ? "Resume call" : opt.call ? "Answer call" : "Start call") : "New test number"}</button>`;
    $("#join").onclick = () =>
      opt ? join(opt, $("#auto").checked) : newTest();
    document
      .querySelectorAll(".choose")
      .forEach((b) =>
        b.setAttribute("aria-pressed", b.dataset.voice === chosenVoice),
      );
    $("#privacy").textContent =
      (live
        ? "Gemini via GapGPT transcribes your speech and reasons over the transcript using API credit. "
        : "Offline rehearsal uses English speech recognition. ") +
      "Iris and Miles use bundled speech. " +
      "This app keeps audio and transcripts in its database.";
  }
  async function newTest() {
    if (busy) return;
    const number = Array.from(
      { length: 100 },
      (_, i) => "+12025550" + (100 + i),
    ).find((n) => state.contacts.every((p) => p.phone !== n));
    if (!number) throw Error("Use Call list to add a different test number.");
    busy = true;
    try {
      await api("contacts", { phone: number });
    } finally {
      busy = false;
    }
    await refresh("liveTab", "");
    const opt = Array.from($("#number").options).find((o) =>
      o.textContent.startsWith(number),
    );
    if (opt) {
      opt.selected = true;
      $("#number").dispatchEvent(new Event("change"));
    }
  }
  $("#number").onchange = show;
  $("#newTest").onclick = newTest;
  document.querySelectorAll(".choose").forEach(
    (b) =>
      (b.onclick = () => {
        player.pause();
        chosenVoice = b.dataset.voice;
        show();
      }),
  );
  document.querySelectorAll(".preview").forEach(
    (b) =>
      (b.onclick = async () => {
        if (!player.paused && player.src.endsWith("/" + b.id)) {
          player.pause();
          return;
        }
        player.pause();
        single = true;
        player.src = "/api/preview/" + b.id;
        await player.play();
      }),
  );
  show();
}
function resetPreviews() {
  document
    .querySelectorAll(".preview")
    .forEach(
      (b) =>
        (b.innerHTML = icon(
          !player.paused && player.src.endsWith("/" + b.id) ? "pause" : "play",
          14,
        )),
    );
}
player.addEventListener("pause", resetPreviews);
player.addEventListener("play", resetPreviews);

async function join({ p, call }, auto) {
  if (busy) return;
  busy = true;
  notice.textContent = "";
  player.pause();
  document
    .querySelectorAll(
      "nav button,#actions button,.studio button,.studio input,.studio select",
    )
    .forEach((b) => (b.disabled = true));
  $("#phase").textContent = "Connecting…";
  try {
    if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode)
      throw Error(
        "Open this page in Chrome or Edge on localhost or HTTPS for microphone access.",
      );
    const ctx = new AudioContext();
    session = new Interview(ctx, auto);
    await ctx.resume();
    await ctx.audioWorklet.addModule("/static/capture.js");
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    session.connect(stream);
    if (!call) call = await api("start", { phone: p.phone });
    const path = "call/" + call.id;
    const c =
      call.state === "listening"
        ? await api(path)
        : await api(path + "/answer", { voice: chosenVoice });
    await session.begin(c);
  } catch (e) {
    await leave("liveTab", call?.id || "");
    message(
      ["NotAllowedError", "NotFoundError", "NotReadableError"].includes(e.name)
        ? "Couldn’t open your microphone. Allow access in the browser, check your Windows sound settings and try again."
        : e,
    );
  }
}
async function leave(next, id) {
  session?.dispose();
  session = null;
  busy = false;
  document.querySelectorAll("nav button").forEach((b) => (b.disabled = false));
  await refresh(next, id);
}
window.addEventListener("pagehide", () => session?.dispose());
class Interview {
  constructor(ctx, auto) {
    this.ctx = ctx;
    this.auto = auto;
    this.generation = 0;
    this.paused = false;
    this.listening = false;
    this.phase = "connecting";
    this.reset();
  }
  connect(stream) {
    this.stream = stream;
    this.track = stream.getAudioTracks()[0];
    this.track.enabled = false;
    this.track.onended = () => {
      this.pause(true);
      message(
        "Microphone disconnected. Reconnect it and reload the page to resume.",
      );
    };
    this.capture = new AudioWorkletNode(this.ctx, "speech-capture", {
      outputChannelCount: [1],
    });
    this.ctx
      .createMediaStreamSource(stream)
      .connect(this.capture)
      .connect(this.ctx.destination);
    this.capture.port.onmessage = (e) => {
      if (this.listening && e.data.generation === this.generation)
        this.samples(e.data.samples);
    };
  }
  async begin(c) {
    this.call = c;
    this.path = "call/" + c.id;
    $("#subtitle").textContent = c.phone + " · " + c.engine;
    $("#actions").innerHTML =
      `<button class="btn danger" id="discard">Discard preference</button>`;
    $("#studioSide").innerHTML =
      `<div class="head between"><h2>Live transcript</h2><span id="turnCount"></span></div><div role="log" id="stream"></div><div class="strip" id="hint">Your preference is checked at the end of the call.</div>`;
    $("#controls").innerHTML = `<div class="row talk-buttons">
      <button class="btn" id="mute"></button>
      <button class="btn" id="send">${icon("check")} Send answer</button>
      <button class="btn hang" id="end">${icon("phone")} End call</button></div>
      <label class="row toggle"><input type="checkbox" id="auto" ${this.auto ? "checked" : ""}> Hands-free</label>`;
    $("#mute").onclick = () => this.pause(!this.paused);
    $("#auto").onchange = (e) => {
      this.auto = e.target.checked;
      if (this.auto && !this.detected) this.reset();
      if (this.listening) this.explain();
    };
    $("#send").onclick = () => this.submit("send");
    $("#end").onclick = () => this.submit("end");
    $("#discard").onclick = () => {
      if (
        confirm(
          "End this call without saving a preference? The recording and transcript will stay in call history.",
        )
      )
        this.submit("discard");
    };
    this.started = Date.now();
    this.timer = setInterval(
      () =>
        ($("#clock").textContent = fmt(
          (Date.now() - this.started) / 1000,
        ).padStart(5, "0")),
      500,
    );
    this.render();
    await this.playReply();
  }
  render() {
    const c = this.call,
      log = $("#stream"),
      previous = log.children.length;
    log.insertAdjacentHTML(
      "beforeend",
      c.turns
        .slice(previous)
        .map(
          (t) =>
            `<div class="dialog ${t.role}"><div class="icon ${t.role}">${icon(t.role)}</div><div><b>${t.role === "caller" ? "You" : voices[t.voice] || "Agent"}</b><p dir="auto">${esc(t.text)}</p>${pipelineStatus(t)}</div></div>`,
        )
        .join(""),
    );
    log.scrollTop = log.scrollHeight;
    $("#turnCount").innerHTML = tag(
      c.turns.filter((t) => t.role === "caller").length + " answers",
      "violet",
    );

  }
  status(key, title, guide) {
    this.phase = key;
    $("#stage").dataset.phase = key;
    $("#phase").textContent = title;
    $("#guide").textContent = guide;
    $("#mute").innerHTML = icon("mic") + (this.paused ? " Resume" : " Mute");
    $("#send").disabled = !this.listening || !this.detected;
    const locked = key === "processing" || this.call.state === "closed";
    $("#end").disabled = $("#discard").disabled = locked;
    $("#mute").disabled = locked || key === "playing";
    $("#auto").disabled = locked;
  }
  async playReply() {
    const c = this.call,
      reply = c.turns.at(-1);
    if (reply.role === "agent") {
      this.status(
        "playing",
        (voices[reply.voice] || "Interviewer") + " is speaking",
        reply.text,
      );
      try {
        const response = await fetch(`/api/audio/${c.id}/${reply.seq}`);
        if (!response.ok) throw Error();
        const buf = await this.ctx.decodeAudioData(
          await response.arrayBuffer(),
        );
        if (this.phase !== "playing" || this.call !== c) return;
        await new Promise((resolve) => {
          const src = this.ctx.createBufferSource();
          this.source = src;
          src.buffer = buf;
          src.connect(this.ctx.destination);
          src.onended = resolve;
          src.start();
        });
        await new Promise((r) => setTimeout(r, 220));
      } catch {
        message(
          "Couldn’t play the spoken reply. You can read it in the transcript.",
        );
      }
      if (this.phase !== "playing" || this.call !== c) return;
      this.source = null;
    }
    if (c.state === "closed") return leave("calls", c.id);
    this.reset();
    this.listen();
  }
  reset() {
    this.parts = [];
    this.total = 0;
    this.speech = 0;
    this.quiet = 0;
    this.detected = false;
  }
  explain() {
    this.status(
      "listening",
      this.detected ? "Hearing you…" : "Listening",
      (this.auto
        ? "Pause to send your answer."
        : "Click Send answer when you finish speaking.") +
        " Say “goodbye” or click End call to finish.",
    );
  }
  listen() {
    if (this.paused) {
      this.status("paused", "Microphone muted", "Resume when you’re ready.");
      return;
    }
    this.track.enabled = true;
    this.listening = true;
    this.capture.port.postMessage(++this.generation);
    this.explain();
  }
  stop() {
    this.listening = false;
    this.track.enabled = false;
    this.capture.port.postMessage(0);
    $("#meter div").style.width = "0";
  }
  pause(muted) {
    this.paused = muted;
    if (muted) this.stop();
    this.listen();
  }
  samples(block) {
    const rate = this.ctx.sampleRate,
      n = block.length;
    let power = 0;
    for (const f of block) power += f * f;
    const level = Math.sqrt(power / n);
    $("#meter div").style.width = Math.min(100, level * 630) + "%";
    this.parts.push(block);
    this.total += n;
    if (level > 0.011) {
      this.speech += n;
      this.quiet = 0;
    } else {
      this.quiet += n;
      if (this.quiet > rate * 0.18 && !this.detected) this.speech = 0;
    }
    if (!this.detected && this.speech >= rate * 0.1) {
      this.detected = true;
      this.explain();
    }
    // Before speech, keep only a short lead-in. Silence never creates an API request.
    if (this.auto && !this.detected && this.total > rate * 0.5) {
      this.total -= this.parts.shift().length;
    }
    if (!this.auto && this.total > rate * 0.18) $("#send").disabled = false;
    if (!this.detected && this.total >= rate * 119.5) this.reset();
    if (
      this.detected &&
      ((this.auto && this.quiet >= rate * 1.45) || this.total >= rate * 119.5)
    )
      this.submit("send");
  }
  async wave() {
    const rate = this.ctx.sampleRate;
    const target = new OfflineAudioContext(
      1,
      Math.ceil((this.total * 16000) / rate),
      16000,
    );
    const pcm = target.createBuffer(1, this.total, rate);
    let offset = 0;
    for (const part of this.parts) {
      pcm.copyToChannel(part, 0, offset);
      offset += part.length;
    }
    const source = target.createBufferSource();
    source.buffer = pcm;
    source.connect(target.destination);
    source.start();
    return makeWav((await target.startRendering()).getChannelData(0));
  }
  async submit(kind) {
    if (this.phase === "processing" || this.call.state === "closed") return;
    if (kind === "send" && !this.listening) return;
    const pending =
      this.total >= this.ctx.sampleRate * 0.1 &&
      (this.detected || kind === "send");
    this.stop();
    this.status(
      "processing",
      kind === "send" ? "Thinking…" : "Ending call…",
      "The microphone is off while your answer is processed.",
    );
    this.source?.stop();
    this.source = null;
    try {
      if (pending && kind !== "discard") {
        this.call = await api(
          this.path + (kind === "end" ? "/turn?final=true" : "/turn"),
          await this.wave(),
        );
        this.reset();
        this.render();
      }
      if (kind !== "send" && this.call.state !== "closed") {
        this.call = await api(this.path + "/" + kind, {});
        this.render();
      }
      await this.playReply();
    } catch (e) {
      await leave("liveTab", this.call.id);
      message("Call interrupted. Check Calls before retrying. " + e.message);
    }
  }
  dispose() {
    clearInterval(this.timer);
    this.phase = "disposed";
    this.listening = false;
    this.stream?.getTracks().forEach((track) => track.stop());
    this.capture?.disconnect();
    this.ctx.close();
  }
}
