"use strict";
// Hexora on the phone: talk or type, the PC does it, the answer is shown and spoken.

const $ = (id) => document.getElementById(id);
const store = {
  get(k, d) { try { const v = localStorage.getItem("hexora." + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("hexora." + k, JSON.stringify(v)); } catch (e) {} },
};
let token = store.get("token", null);
let since = -1;
let online = false;
let where = store.get("where", "phone");
let autoSend = store.get("auto", true);

// ------------------------------------------------------------ the log
let current = null;   // the entry being filled (what you said, then Hexora's answer)
function entry(said, cls) {
  $("hint").style.display = "none";
  const it = document.createElement("div");
  it.className = "item" + (cls ? " " + cls : "");
  const t = new Date();
  it.innerHTML = '<span class="meta"></span><div class="said"></div><div class="ans"></div>';
  it.querySelector(".meta").textContent = t.getHours().toString().padStart(2, "0") + ":" + t.getMinutes().toString().padStart(2, "0");
  it.querySelector(".said").textContent = said;
  $("group").appendChild(it);
  $("log").scrollTop = $("log").scrollHeight;
  return it;
}
function answer(it, text, err, image) {
  it.classList.toggle("err", !!err);
  it.querySelector(".ans").textContent = text;
  if (image) {
    const img = document.createElement("img");
    fetch(image, { headers: { "X-Token": token } }).then((r) => r.blob()).then((b) => { img.src = URL.createObjectURL(b); });
    it.appendChild(img);
  }
  $("log").scrollTop = $("log").scrollHeight;
}

const CHIPS = ["Ekranda ne var?", "Şarkıyı geç", "Sesi kıs", "Hava nasıl?", "Bugün neyim var?", "Pil kaç?",
  "Dolar kaç?", "Bilgisayarı kilitle", "Neler yapabilirsin?"];
for (const c of CHIPS) {
  const b = document.createElement("button");
  b.className = "chip"; b.textContent = c;
  b.addEventListener("click", () => { unlockAudio(); ask(c.replace(/\?$/, "")); });
  $("chips").appendChild(b);
}

async function api(path, body, raw) {
  const opt = { headers: { "X-Token": token || "" } };
  if (raw) { opt.method = "POST"; opt.body = raw; opt.headers["Content-Type"] = "application/octet-stream"; }
  else if (body !== undefined) { opt.method = "POST"; opt.body = JSON.stringify(body); opt.headers["Content-Type"] = "application/json"; }
  const r = await fetch(path, opt);
  if (r.status === 401) { token = null; store.set("token", null); render(); throw new Error("unpaired"); }
  return r.json();
}

let thinking = false;
async function ask(text, it) {
  text = text.trim();
  if (!text || !token) return;
  it = it || entry(text);
  it.classList.remove("live");
  it.querySelector(".said").textContent = text;
  it.querySelector(".ans").textContent = "…";
  setOrb("think");
  thinking = true;
  try {
    const r = await api("/api/ask", { text, voice: where === "phone", pc_voice: where === "pc" });
    answer(it, r.text || "…", r.ok === false, r.image);
    if (where === "phone" && r.text) speak(r.text, r.audio);
  } catch (e) {
    answer(it, "Bilgisayara ulaşamıyorum. Aynı Wi-Fi'da mısın?", true);
  } finally {
    thinking = false;
    setOrb("");
  }
}

$("input").addEventListener("input", () => { $("send").disabled = !$("input").value.trim(); });
$("form").addEventListener("submit", (e) => {
  e.preventDefault(); unlockAudio();
  const t = $("input").value; $("input").value = ""; $("send").disabled = true; ask(t);
});

// ------------------------------------------------------------ speaking (PC's natural voice, or the phone's own)
const player = new Audio();
let unlocked = false;
function unlockAudio() {
  if (unlocked) return;
  unlocked = true;
  // iPhones only let a page play sound after a tap; a silent play inside that tap opens the door
  player.src = silentWav();
  player.play().catch(() => {});
}
function silentWav() {
  const n = 800, buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
  const w = (o, str) => { for (let i = 0; i < str.length; i++) v.setUint8(o + i, str.charCodeAt(i)); };
  w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVE"); w(12, "fmt "); v.setUint32(16, 16, true);
  v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 16000, true); v.setUint32(28, 32000, true);
  v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, n * 2, true);
  return URL.createObjectURL(new Blob([buf], { type: "audio/wav" }));
}
function speak(text, audioUrl) {
  if (audioUrl) {
    fetch(audioUrl, { headers: { "X-Token": token } }).then(async (r) => {
      if (r.status !== 200) throw new Error("no audio");
      const blob = await r.blob();
      player.src = URL.createObjectURL(blob);
      setOrb("talk");
      player.onended = () => setOrb("");
      await player.play();
    }).catch(() => phoneVoice(text));
  } else phoneVoice(text);
}
function phoneVoice(text) {
  if (!("speechSynthesis" in window)) return;
  const u = new SpeechSynthesisUtterance(text);
  u.lang = pcLang;
  const v = speechSynthesis.getVoices().find((x) => x.lang && x.lang.toLowerCase().startsWith(pcLang.slice(0, 2).toLowerCase()));
  if (v) u.voice = v;
  speechSynthesis.cancel();
  speechSynthesis.speak(u);
}

// ------------------------------------------------------------ listening
// 1) the phone's own speech recognition (Chrome on Android, Safari on iPhone) writes it down;
// 2) otherwise the raw sound goes to the PC, whose recognizer writes it down.
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec = null, live = null, recording = false;

function setOrb(mode) {
  const o = $("mic");
  o.classList.toggle("on", mode === "listen");
  o.classList.toggle("think", mode === "think");
  orbMode = mode;
}

$("mic").addEventListener("click", () => {
  unlockAudio();
  if (thinking) return;
  if (recording) { stopListening(true); return; }
  if (SR) startNative(); else startRaw();
});

function startNative() {
  rec = new SR();
  rec.lang = pcLang;
  rec.interimResults = true;
  rec.continuous = !autoSend;
  let finalText = "";
  live = entry("Dinliyorum…", "live");
  recording = true; setOrb("listen");
  rec.onresult = (e) => {
    let interim = "";
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const t = e.results[i][0].transcript;
      if (e.results[i].isFinal) finalText += t; else interim += t;
    }
    live.querySelector(".said").textContent = (finalText + " " + interim).trim() || "Dinliyorum…";
    level = 0.8;
  };
  rec.onerror = (e) => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") { rec = null; recording = false; if (live) live.remove(); live = null; setOrb(""); startRaw(); return; }
  };
  rec.onend = () => {
    recording = false; setOrb("");
    const shown = live ? live.querySelector(".said").textContent : "";
    const t = (finalText || (shown !== "Dinliyorum…" ? shown : "")).trim();
    const it = live; live = null;
    if (t) ask(t, it); else if (it) it.remove();
  };
  try { rec.start(); } catch (e) { recording = false; setOrb(""); }
}

let ctx = null, src = null, proc = null, chunks = [], silentFor = 0, spoke = false, stream = null;
async function startRaw() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (e) { answer(entry("Mikrofon"), "Mikrofon izni verilmedi.", true); return; }
  ctx = new (window.AudioContext || window.webkitAudioContext)();
  src = ctx.createMediaStreamSource(stream);
  proc = ctx.createScriptProcessor(4096, 1, 1);
  chunks = []; silentFor = 0; spoke = false;
  live = entry("Dinliyorum…", "live");
  recording = true; setOrb("listen");
  const started = performance.now();
  proc.onaudioprocess = (e) => {
    const x = e.inputBuffer.getChannelData(0);
    let s = 0; for (let i = 0; i < x.length; i += 4) s += x[i] * x[i];
    const rms = Math.sqrt(s / (x.length / 4));
    level = Math.min(1, rms * 8);
    chunks.push(downsample(x, ctx.sampleRate));
    if (rms > 0.02) { spoke = true; silentFor = 0; } else silentFor += x.length / ctx.sampleRate;
    const long = (performance.now() - started) / 1000;
    if (autoSend && ((spoke && silentFor > 1.1) || long > 12 || (!spoke && long > 6))) stopListening(true);
  };
  src.connect(proc); proc.connect(ctx.destination);
}

function downsample(x, rate) {
  const ratio = rate / 16000, n = Math.floor(x.length / ratio), out = new Int16Array(n);
  for (let i = 0; i < n; i++) { const v = x[Math.floor(i * ratio)]; out[i] = Math.max(-1, Math.min(1, v)) * 32767; }
  return out;
}

async function stopListening(send) {
  if (rec) { try { rec.stop(); } catch (e) {} rec = null; return; }
  if (!recording) return;
  recording = false; setOrb("");
  try { proc.disconnect(); src.disconnect(); stream.getTracks().forEach((t) => t.stop()); ctx.close(); } catch (e) {}
  const total = chunks.reduce((a, c) => a + c.length, 0);
  const pcm = new Int16Array(total); let o = 0;
  for (const c of chunks) { pcm.set(c, o); o += c.length; }
  if (!send || !spoke) { if (live) live.remove(); live = null; return; }
  const it = live; live = null;
  it.querySelector(".said").textContent = "…";
  setOrb("think");
  try {
    const r = await api("/api/hear", undefined, pcm.buffer);
    if (r.text) ask(r.text, it); else { answer(it, "Duyamadım, bir daha söyler misin?", true); it.querySelector(".said").textContent = "—"; setOrb(""); }
  } catch (e) { it.remove(); setOrb(""); }
}

// ------------------------------------------------------------ level bars in the mic button
let level = 0, orbMode = "";
const bars = [...document.querySelectorAll("#levels i")];
function draw() {
  if (orbMode === "listen") {
    bars.forEach((b, i) => { const k = [0.5, 0.8, 1, 0.8, 0.5][i]; b.style.height = (6 + Math.min(1, level) * 18 * k * (0.7 + Math.random() * 0.3)) + "px"; });
  }
  level *= 0.85;
  requestAnimationFrame(draw);
}
requestAnimationFrame(draw);

// ------------------------------------------------------------ pairing & live events from the PC
async function pairFromHash() {
  const m = location.hash.match(/k=([A-Za-z0-9_-]+)/);
  if (!m) return;
  history.replaceState(null, "", "/");
  const ua = navigator.userAgent;
  const name = /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) ? "iPad" : /Android/.test(ua) ? "Android" : "Telefon";
  try {
    const r = await fetch("/api/pair", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code: m[1], name }) });
    if (r.ok) { const j = await r.json(); token = j.token; store.set("token", token); }
  } catch (e) {}
}

let pcEntry = null;
function ding() {
  try {
    const ac = new (window.AudioContext || window.webkitAudioContext)(), o = ac.createOscillator(), g = ac.createGain();
    o.frequency.value = 880; g.gain.setValueAtTime(0.15, ac.currentTime); g.gain.exponentialRampToValueAtTime(0.001, ac.currentTime + 0.6);
    o.connect(g); g.connect(ac.destination); o.start(); o.stop(ac.currentTime + 0.6);
  } catch (e) {}
}

async function poll() {
  for (;;) {
    if (!token) { await sleep(1500); continue; }
    try {
      const s = await api("/api/state?since=" + since);
      pcName = s.name || "";
      pcLang = s.lang === "en" ? "en-US" : "tr-TR";
      setOnline(true);
      if (since >= 0) {
        for (const ev of s.events || []) {
          if (ev.kind === "reminder") { answer(entry("Hatırlatma", "event"), ev.text.replace(/^Hatırlatma: /, "")); if (navigator.vibrate) navigator.vibrate([200, 100, 200]); ding(); if (where === "phone") speak(ev.text, ev.audio); }
          else if (ev.kind === "pc-said" && ev.who === "me") { pcEntry = entry(ev.text); pcEntry.querySelector(".meta").textContent += " · bilgisayar"; }
          else if (ev.kind === "pc-said" && pcEntry) { answer(pcEntry, ev.text); pcEntry = null; }
        }
      }
      since = s.v;
    } catch (e) { setOnline(false); await sleep(2500); }
  }
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let pcName = "";
let pcLang = "tr-TR";
function setOnline(on) {
  online = on;
  $("pill").className = "pc " + (on ? "on" : "off");
  $("pilltx").textContent = on ? (pcName ? pcName + " bağlı" : "Bağlı") : "Bağlantı yok";
}
function render() { document.body.classList.toggle("unpaired", !token); }

// ------------------------------------------------------------ settings sheet
function seg(id, value, set) {
  document.querySelectorAll("#" + id + " button").forEach((b) => {
    b.classList.toggle("on", b.dataset.v === String(value));
    b.onclick = () => { set(b.dataset.v); document.querySelectorAll("#" + id + " button").forEach((x) => x.classList.toggle("on", x === b)); };
  });
}
seg("where", where, (v) => { where = v; store.set("where", v); });
seg("auto", autoSend ? "1" : "0", (v) => { autoSend = v === "1"; store.set("auto", autoSend); });
$("gear").onclick = () => $("sheet").classList.add("open");
$("sendbtn").onclick = () => $("share").classList.add("open");
for (const id of ["sheet", "share"]) $(id).addEventListener("click", (e) => { if (e.target.id === id) $(id).classList.remove("open"); });

// ------------------------------------------------------------ sending a link or files to the PC
$("linkform").addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = $("linkin").value.trim();
  if (!/^https?:\/\//i.test(url)) { $("sharenote").textContent = "Bu bir link değil."; return; }
  try { await api("/api/link", { url }); $("sharenote").textContent = "Bilgisayarda açıldı."; $("linkin").value = ""; }
  catch (err) { $("sharenote").textContent = "Gönderilemedi."; }
});
$("filein").addEventListener("change", async () => {
  const files = [...$("filein").files];
  for (const f of files) {
    $("sharenote").textContent = f.name + " gönderiliyor…";
    await new Promise((done) => {
      const x = new XMLHttpRequest();
      x.open("POST", "/api/upload?name=" + encodeURIComponent(f.name));
      x.setRequestHeader("X-Token", token);
      x.upload.onprogress = (ev) => { if (ev.lengthComputable) $("sharenote").textContent = f.name + " %" + Math.round(ev.loaded * 100 / ev.total); };
      x.onload = () => { $("sharenote").textContent = x.status === 200 ? f.name + " gönderildi." : "Gönderilemedi."; done(); };
      x.onerror = () => { $("sharenote").textContent = "Gönderilemedi."; done(); };
      x.send(f);
    });
  }
  $("filein").value = "";
});
$("forget").onclick = async () => { try { await api("/api/forget", {}); } catch (e) {} token = null; store.set("token", null); $("sheet").classList.remove("open"); render(); };

(async () => { await pairFromHash(); render(); poll(); })();
