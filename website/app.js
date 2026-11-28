// KAAN BACHAO - online version (same rules as kaan_brain.py in the Python project)
"use strict";

const RATE = 16000;
const EXAMPLES = [[30, "Whisper"], [60, "Normal talking"], [80, "Busy road traffic"],
  [90, "Pressure cooker whistle, close by"], [100, "Wedding DJ, 10 metres away"],
  [110, "Standing next to the DJ speaker"], [140, "Firecracker near the ear"]];
const ROUNDS = 12, START_SNR = 0, STEP = 2, NOISE_LEVEL = 0.05;
// Quick mode for judges: 5 rounds, start softer (-4 dB), bigger steps (3 dB), average the last 4.
const MODES = { quick: { rounds: 5, start: -4, step: 3, last: 4 }, full: { rounds: ROUNDS, start: START_SNR, step: STEP, last: 8 } };
const $ = (id) => document.getElementById(id);

// ---------- storage (only on this device) ----------
function load() { try { return JSON.parse(localStorage.getItem("kaan") || '{"tests":[],"noise":[]}'); } catch { return { tests: [], noise: [] }; } }
function store(d) { try { localStorage.setItem("kaan", JSON.stringify(d)); } catch {} }
const now = () => new Date().toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

// ---------- PART 1: sound meter rules ----------
function loudnessDb(samples, offset) {
  let sum = 0; for (const s of samples) sum += s * s;
  const rms = Math.sqrt(sum / samples.length);
  if (rms < 1e-9) return 0;
  return Math.max(0, Math.round(20 * Math.log10(rms) + offset));
}
const safeMinutes = (db) => db < 85 ? null : 480 / Math.pow(2, (db - 85) / 3);
const meterColour = (db) => db < 70 ? "green" : db < 85 ? "yellow" : "red";
function meterMessage(db) {
  const m = safeMinutes(db);
  if (m === null) return db < 70 ? ["Safe for your ears.", "कानों के लिए सुरक्षित है।"] : ["A bit loud, but OK.", "थोड़ा तेज़ है, पर ठीक है।"];
  if (m >= 60) { const h = Math.round(m / 6) / 10; return [`Loud! Safe for about ${h} hours a day.`, `तेज़ आवाज़! दिन में लगभग ${h} घंटे ही ठीक है।`]; }
  if (m >= 1) { const r = Math.round(m); return [`Danger! Safe for only ${r} ${r === 1 ? "minute" : "minutes"}. Move away from the speaker.`, `खतरा! सिर्फ़ ${r} मिनट ही ठीक है। स्पीकर से दूर जाइए।`]; }
  const s = Math.max(1, Math.round(m * 60));
  return [`Very dangerous! Ears can be hurt in ${s} seconds. Move away now.`, `बहुत खतरनाक! ${s} सेकंड में कान खराब हो सकते हैं। अभी दूर जाइए।`];
}
function closestExample(db) { let b = EXAMPLES[0]; for (const e of EXAMPLES) if (Math.abs(e[0] - db) < Math.abs(b[0] - db)) b = e; return b[1]; }
function safeText(db) { const m = safeMinutes(db); if (m === null) return "All day"; if (m >= 60) return `${Math.round(m / 6) / 10} hours`; if (m >= 1) return `${Math.round(m)} min`; return `${Math.max(1, Math.round(m * 60))} seconds`; }

// ---------- PART 2: hearing check rules ----------
const newDigits = () => [0, 1, 2].map(() => Math.floor(Math.random() * 10));
const checkAnswer = (typed, digits) => typed.join("") === digits.join("");
const nextSnr = (snr, right, step = STEP) => Math.max(-20, Math.min(10, right ? snr - step : snr + step));
function threshold(hist, n = 8) { const last = hist.slice(-n); return Math.round(10 * last.reduce((a, b) => a + b, 0) / last.length) / 10; }
const kaanScore = (t) => Math.max(0, Math.min(100, Math.round((4 - t) / 16 * 100)));
function resultMessage(t) {
  if (t <= -8) return ["green", "Your hearing check looks good. Keep your ears safe from loud DJs!", "आपके कान अच्छे लग रहे हैं। तेज़ DJ से कान बचाकर रखिए!"];
  if (t <= -5) return ["yellow", "Not clear. Please do the test again in a quiet room.", "पक्का नहीं कह सकते। शांत कमरे में फिर से टेस्ट कीजिए।"];
  return ["red", "Please get your ears checked by an ENT doctor. The district hospital tests hearing for free.", "कृपया कान के डॉक्टर (ENT) से जाँच कराइए। ज़िला अस्पताल में मुफ़्त जाँच होती है।"];
}

// ---------- audio ----------
let ctx = null;
function audio() { if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)(); if (ctx.state === "suspended") ctx.resume(); return ctx; }
const digitSounds = [];
async function loadDigits() {
  if (digitSounds.length === 10) return;
  const c = audio();
  const bufs = await Promise.all([...Array(10).keys()].map(async (d) => {
    const r = await fetch(`sounds/${d}.mp3`); return c.decodeAudioData(await r.arrayBuffer());
  }));
  bufs.forEach((b, i) => { digitSounds[i] = resample(b.getChannelData(0), b.sampleRate); });
}
function resample(data, rate) {
  if (rate === RATE) return Float32Array.from(data);
  const out = new Float32Array(Math.floor(data.length * RATE / rate));
  for (let i = 0; i < out.length; i++) out[i] = data[Math.floor(i * rate / RATE)];
  return out;
}
function gauss() { let u = 0, v = 0; while (!u) u = Math.random(); while (!v) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }

function makeRound(digits, snr) {
  const gap = Math.round(0.3 * RATE), pad = Math.round(0.5 * RATE);
  const parts = digits.map((d) => digitSounds[d]);
  const speechLen = parts.reduce((a, p) => a + p.length + gap, 0);
  const speech = new Float32Array(speechLen);
  let pos = 0, sum = 0, n = 0;
  for (const p of parts) { speech.set(p, pos); pos += p.length + gap; for (const s of p) { if (s !== 0) { sum += s * s; n++; } } }
  const gain = NOISE_LEVEL * Math.pow(10, snr / 20) / Math.sqrt(sum / n);
  const mix = new Float32Array(speechLen + 2 * pad);
  let peak = 0;
  for (let i = 0; i < mix.length; i++) {
    mix[i] = gauss() * NOISE_LEVEL;
    if (i >= pad && i < pad + speechLen) mix[i] += speech[i - pad] * gain;
    peak = Math.max(peak, Math.abs(mix[i]));
  }
  if (peak > 0.95) for (let i = 0; i < mix.length; i++) mix[i] *= 0.95 / peak;
  return mix;
}
function play(samples, ear) {
  const c = audio();
  const buf = c.createBuffer(2, samples.length, RATE);
  if (ear !== "right") buf.copyToChannel(samples, 0);
  if (ear !== "left") buf.copyToChannel(samples, 1);
  const src = c.createBufferSource(); src.buffer = buf; src.connect(c.destination); src.start();
  return new Promise((res) => { src.onended = res; });
}
function makeDjBeat(seconds = 4, bpm = 120) {
  const boomLen = Math.round(0.25 * RATE), beat = new Float32Array(seconds * RATE), step = Math.round(RATE * 60 / bpm);
  for (let start = 0; start < beat.length - boomLen; start += step)
    for (let i = 0; i < boomLen; i++) { const t = i / RATE; beat[start + i] += Math.sin(2 * Math.PI * 60 * t) * Math.exp(-t * 12); }
  for (let i = 0; i < beat.length; i++) beat[i] = Math.max(-1, Math.min(1, (beat[i] + gauss() * 0.05) * 0.8));
  return beat;
}

// ---------- tabs ----------
document.querySelectorAll("nav button").forEach((b) => b.onclick = () => {
  document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("on", t.id === b.dataset.tab));
  if (b.dataset.tab === "results") showResults();
});

// ---------- SCREEN 1: meter ----------
const offsetBox = $("offset");
try { offsetBox.value = localStorage.getItem("kaanOffset") || 100; } catch {}
offsetBox.onchange = () => { try { localStorage.setItem("kaanOffset", offsetBox.value); } catch {} };
const tbody = document.querySelector("#safeTable tbody");
EXAMPLES.forEach(([db, what]) => { tbody.insertAdjacentHTML("beforeend", `<tr><td>${what}</td><td>${db}</td><td>${safeText(db)}</td></tr>`); });

let stream = null, analyser = null, peak = 0, lastShow = 0, listening = false;
function showDb(db) {
  const box = $("meterBox"); box.className = "meter " + meterColour(db);
  $("dbNum").textContent = db + " dB";
  $("dbBar").style.width = Math.min(100, Math.max(2, (db - 30) / 90 * 100)) + "%";
  const [en, hi] = meterMessage(db); $("dbEn").textContent = en; $("dbHi").textContent = hi;
  $("dbLike").textContent = "About as loud as: " + closestExample(db);
}
async function startListening() {
  if (listening) return stopListening();
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  } catch (e) { $("dbEn").textContent = "Microphone blocked. Please allow the mic in the browser."; return; }
  const c = audio(); analyser = c.createAnalyser(); analyser.fftSize = 4096;
  c.createMediaStreamSource(stream).connect(analyser);
  listening = true; $("listenBtn").innerHTML = "⏹ Stop listening <kbd>Space</kbd>";
  const data = new Float32Array(analyser.fftSize);
  const tick = (t) => {
    if (!listening) return;
    analyser.getFloatTimeDomainData(data);
    if (t - lastShow > 150) {
      const db = loudnessDb(data, Number(offsetBox.value) || 100);
      peak = Math.max(peak, db); $("peak").textContent = peak + " dB"; showDb(db); lastShow = t;
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
function stopListening() {
  listening = false; if (stream) stream.getTracks().forEach((t) => t.stop());
  $("listenBtn").innerHTML = "🎤 Start listening <kbd>Space</kbd>";
  if (peak) showDb(peak);
}
$("listenBtn").onclick = startListening;
$("beatBtn").onclick = async () => { if (!listening) await startListening(); play(makeDjBeat(), "both"); };
$("resetPeak").onclick = () => { peak = 0; $("peak").textContent = "--"; };
$("saveNoise").onclick = () => {
  if (!peak) { alertMsg("Measure something first."); return; }
  const d = load(); d.noise.push({ when: now(), place: $("place").value || "Unknown", db: peak }); store(d);
  $("saveNoise").textContent = "✅ Saved"; setTimeout(() => $("saveNoise").textContent = "💾 Save", 1500);
};
function alertMsg(t) { $("dbEn").textContent = t; }

// ---------- SCREEN 2: hearing check ----------
let test = null;
$("volBtn").onclick = async () => { await loadDigits(); play(makeRound([1, 2, 3], 10), $("ear").value); };
$("startBtn").onclick = async () => {
  $("startBtn").disabled = true;
  try { await loadDigits(); } catch (e) { $("startBtn").disabled = false; return; }
  const mode = (document.querySelector('input[name="mode"]:checked') || {}).value || "quick", m = MODES[mode];
  test = { mode, ...m, who: $("nick").value || "Guest", ear: $("ear").value, snr: m.start, digits: newDigits(), hist: [], right: [], typed: [], busy: false };
  $("before").hidden = true; $("after").hidden = true; $("during").hidden = false; $("startBtn").disabled = false;
  playRound();
};
async function playRound() {
  const n = test.hist.length + 1;
  $("roundTxt").textContent = `Round ${n} of ${test.rounds}`;
  $("prog").style.width = (n - 1) / test.rounds * 100 + "%";
  test.typed = []; drawAnswer(); test.busy = true; $("hint").textContent = "🎧 Listen…";
  await play(makeRound(test.digits, test.snr), test.ear);
  test.busy = false; $("hint").textContent = "Type the 3 numbers you heard";
}
function drawAnswer() { const s = $("answer").children; for (let i = 0; i < 3; i++) s[i].textContent = test.typed[i] ?? ""; }
function press(k) {
  if (!test || $("during").hidden) return;
  if (k === "stop") { test = null; $("during").hidden = true; $("before").hidden = false; return; }
  if (k === "del") { test.typed.pop(); drawAnswer(); return; }
  if (test.typed.length >= 3) return;
  test.typed.push(Number(k)); drawAnswer();
  if (test.typed.length === 3) setTimeout(submit, 250);
}
function submit() {
  const right = checkAnswer(test.typed, test.digits);
  test.hist.push(test.snr); test.right.push(right); test.snr = nextSnr(test.snr, right, test.step);
  if (test.hist.length === test.rounds) return finish();
  test.digits = newDigits(); playRound();
}
function finish() {
  const t = threshold(test.hist, test.last), score = kaanScore(t), [colour, en, hi] = resultMessage(t);
  const d = load(); d.tests.push({ when: now(), who: test.who, ear: test.ear, mode: test.mode, threshold: t, score }); store(d);
  $("prog").style.width = "100%"; $("during").hidden = true; $("after").hidden = false;
  const c = getComputedStyle(document.documentElement).getPropertyValue("--" + colour);
  $("resultBox").style.borderColor = c; $("score").style.color = c; $("score").textContent = score;
  $("scoreInfo").textContent = `Threshold: ${t} dB · ${test.right.filter(Boolean).length} of ${test.rounds} right · ear: ${test.ear} · ${test.mode} test`;
  $("quickNote").hidden = test.mode !== "quick";
  $("resEn").textContent = en; $("resHi").textContent = hi;
  drawStairs(test.hist, test.right);
}
function drawStairs(hist, right) {
  const cv = $("stairs"), g = cv.getContext("2d"), W = cv.width, H = cv.height, lo = -20, hiV = 10;
  g.clearRect(0, 0, W, H); g.font = "16px system-ui"; g.fillStyle = "#64748b";
  const y = (v) => 15 + (hiV - v) / (hiV - lo) * (H - 35), x = (i) => 45 + i * (W - 65) / Math.max(1, hist.length - 1);
  for (let v = hiV; v >= lo; v -= 5) { g.fillText(v + " dB", 2, y(v) + 4); g.strokeStyle = "#e2e8f0"; g.beginPath(); g.moveTo(42, y(v)); g.lineTo(W - 10, y(v)); g.stroke(); }
  g.strokeStyle = "#0b2a5b"; g.lineWidth = 3; g.beginPath(); hist.forEach((v, i) => i ? g.lineTo(x(i), y(v)) : g.moveTo(x(i), y(v))); g.stroke();
  hist.forEach((v, i) => { g.fillStyle = right[i] ? "#16a34a" : "#dc2626"; g.beginPath(); g.arc(x(i), y(v), 7, 0, 7); g.fill(); });
}
document.querySelectorAll(".pad button").forEach((b) => b.onclick = () => press(b.dataset.k || b.textContent));
$("againBtn").onclick = () => { test = null; $("after").hidden = true; $("before").hidden = false; };
document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
  if (test && !$("during").hidden) {
    if (/^[0-9]$/.test(e.key)) press(e.key); else if (e.key === "Backspace") press("del");
  } else if (e.code === "Space" && $("meter").classList.contains("on")) { e.preventDefault(); startListening(); }
});

// ---------- SCREEN 3: results ----------
function showResults() {
  const d = load();
  $("testList").innerHTML = d.tests.length ? `<table><tr><th>When</th><th>Who</th><th>Ear</th><th>Score</th></tr>${d.tests.slice().reverse().map((t) => `<tr><td>${t.when}</td><td>${escapeHtml(t.who)}</td><td>${t.ear}</td><td><b style="color:var(--${resultMessage(t.threshold)[0]})">${t.score}</b></td></tr>`).join("")}</table>` : "<p class='muted'>No tests yet.</p>";
  $("noiseList").innerHTML = d.noise.length ? `<table><tr><th>When</th><th>Where</th><th>dB</th></tr>${d.noise.slice().reverse().map((n) => `<tr><td>${n.when}</td><td>${escapeHtml(n.place)}</td><td><b style="color:var(--${meterColour(n.db)})">${n.db}</b></td></tr>`).join("")}</table>` : "<p class='muted'>No noise readings yet.</p>";
}
function escapeHtml(s) { return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
$("clearAll").onclick = () => { if (confirm("Clear all saved results on this device?")) { store({ tests: [], noise: [] }); showResults(); } };

// ---------- offline ----------
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
