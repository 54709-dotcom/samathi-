const $ = id => document.getElementById(id);
const send = (type, data) => parent.postMessage({isStreamlitMessage: true, type, ...data}, "*");
const NAMES = {white: "เสียงขาว", pink: "เสียงชมพู", brown: "เสียงบราวน์", binaural: "บินอรัลบีตส์"};
const mix = {}, ui = {};
let ctx, master, analyser, rightOsc, beat = 10, playing = false, presets = {}, lastApply = 0;
const gains = {};

function noise(type) {
  const n = ctx.sampleRate * 10, buf = ctx.createBuffer(1, n, ctx.sampleRate), d = buf.getChannelData(0);
  let b0 = 0, b1 = 0, b2 = 0, last = 0;
  for (let i = 0; i < n; i++) {
    const w = Math.random() * 2 - 1;
    if (type === "white") d[i] = w * 0.3;
    else if (type === "pink") {
      b0 = 0.99765 * b0 + w * 0.099046;
      b1 = 0.963 * b1 + w * 0.2965164;
      b2 = 0.57 * b2 + w * 1.0526913;
      d[i] = (b0 + b1 + b2 + w * 0.1848) * 0.1;
    } else d[i] = last = (last + 0.02 * w) / 1.02;
  }
  if (type === "brown") {
    const a = d[0], z = d[n - 1];
    for (let i = 0; i < n; i++) d[i] = (d[i] - a - (z - a) * i / n) * 3;
  }
  const src = ctx.createBufferSource();
  src.buffer = buf; src.loop = true; src.start();
  return src;
}

function init() {
  if (ctx) return;
  ctx = new AudioContext();
  master = ctx.createGain(); analyser = ctx.createAnalyser();
  master.connect(analyser).connect(ctx.destination);
  for (const k in NAMES) { gains[k] = ctx.createGain(); gains[k].connect(master); }
  for (const k of ["white", "pink", "brown"]) noise(k).connect(gains[k]);
  const merger = ctx.createChannelMerger(2);
  [0, 1].forEach(ch => {
    const o = ctx.createOscillator();
    o.frequency.value = 200 + ch * beat;
    o.connect(merger, 0, ch); o.start();
    if (ch) rightOsc = o;
  });
  merger.connect(gains.binaural);
  draw();
}

function update() {
  for (const k in NAMES) {
    ui[k].btn.classList.toggle("on", mix[k].on);
    ui[k].btn.setAttribute("aria-pressed", mix[k].on);
    ui[k].range.value = mix[k].vol;
    if (ctx) gains[k].gain.value = mix[k].on ? mix[k].vol / 100 : 0;
  }
  if (ctx) {
    master.gain.value = $("master").value / 100;
    rightOsc.frequency.value = 200 + beat;
  }
  $("play").textContent = playing ? "⏸ หยุดเสียง" : "▶ เริ่มฟังเลย";
}

async function setPlaying(on) {
  init();
  playing = on;
  if (on && !Object.values(mix).some(m => m.on)) mix.pink.on = true;
  update();
  await (on ? ctx.resume() : ctx.suspend());
}

function load(p) {
  for (const k in NAMES) {
    mix[k].on = k in p.mix;
    if (mix[k].on) mix[k].vol = p.mix[k];
  }
  beat = p.beat;
  update();
}

function chip(box, text, p) {
  const b = document.createElement("button");
  b.textContent = text;
  b.onclick = () => { load(p); setPlaying(true); };
  box.append(b);
}

for (const k in NAMES) {
  mix[k] = {on: false, vol: 40};
  const row = document.createElement("div"), btn = document.createElement("button"), range = document.createElement("input");
  row.className = "row"; btn.textContent = NAMES[k];
  range.type = "range"; range.max = 100; range.setAttribute("aria-label", "ความดัง " + NAMES[k]);
  btn.onclick = () => {
    mix[k].on = !mix[k].on;
    if (mix[k].on) setPlaying(true); else update();
  };
  range.oninput = () => { mix[k].vol = +range.value; update(); };
  row.append(btn, range); $("mixer").append(row);
  ui[k] = {btn, range};
}
$("play").onclick = () => setPlaying(!playing);
$("master").oninput = update;
$("save").onclick = () => {
  const name = $("favName").value.trim();
  const on = Object.fromEntries(Object.entries(mix).filter(([, m]) => m.on).map(([k, m]) => [k, m.vol]));
  if (!name || !Object.keys(on).length) return $("favName").focus();
  send("streamlit:setComponentValue", {dataType: "json", value: {id: String(Date.now()) + Math.random(), name, mix: {mix: on, beat}}});
  $("favName").value = "";
};

function draw() {
  const c = $("wave"), g = c.getContext("2d"), data = new Uint8Array(analyser.fftSize);
  analyser.getByteTimeDomainData(data);
  g.clearRect(0, 0, c.width, c.height);
  g.strokeStyle = "#a5d8ff"; g.lineWidth = 2; g.beginPath();
  data.forEach((v, i) => g.lineTo(i / data.length * c.width, c.height / 2 + (v - 128) / 128 * c.height));
  g.stroke();
  requestAnimationFrame(draw);
}

// ตัวจับเวลา: คำนวณจากเวลาจริง จึงไม่คลาดเมื่อสลับแท็บ
const clock = ms => { const s = Math.max(0, Math.ceil(ms / 1000)); return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };
let focus = true, left = 25 * 60000, pomoEnd = 0, sleepEnd = 0;
function beep() {
  const a = new AudioContext(), o = a.createOscillator(), v = a.createGain();
  v.gain.value = 0.15; o.connect(v).connect(a.destination);
  o.onended = () => a.close(); o.start(); o.stop(a.currentTime + 0.6);
}
function showPomo() {
  $("pomo").textContent = clock(pomoEnd ? pomoEnd - Date.now() : left);
  $("phase").textContent = focus ? "โฟกัส" : "พัก";
  $("pomoStart").textContent = pomoEnd ? "หยุดชั่วคราว" : "เริ่มจับเวลา";
}
$("pomoStart").onclick = () => {
  if (pomoEnd) { left = pomoEnd - Date.now(); pomoEnd = 0; } else pomoEnd = Date.now() + left;
  showPomo();
};
$("pomoReset").onclick = () => { focus = true; left = 25 * 60000; pomoEnd = 0; showPomo(); };
document.querySelectorAll("[data-min]").forEach(b => b.onclick = () => {
  sleepEnd = +b.dataset.min ? Date.now() + b.dataset.min * 60000 : 0;
  $("sleep").textContent = sleepEnd ? clock(sleepEnd - Date.now()) : "ปิดอยู่";
});
setInterval(() => {
  if (pomoEnd && Date.now() >= pomoEnd) {
    focus = !focus; pomoEnd = Date.now() + (focus ? 25 : 5) * 60000; beep();
  }
  showPomo();
  if (!sleepEnd) return;
  if (Date.now() >= sleepEnd) { sleepEnd = 0; setPlaying(false); $("sleep").textContent = "หยุดเสียงแล้ว"; }
  else $("sleep").textContent = clock(sleepEnd - Date.now());
}, 500);

// เชื่อมกับ Python (Streamlit)
let args = {favorites: []};
function renderArgs() {
  $("favs").replaceChildren();
  args.favorites.forEach(f => chip($("favs"), "⭐ " + f.name, f));
  if (args.apply && args.apply.nonce !== lastApply) {
    lastApply = args.apply.nonce;
    load(presets[args.apply.name]);
  }
}
const ready = fetch("presets.json").then(r => r.json()).then(p => {
  presets = p;
  for (const name in p) chip($("presets"), name, p[name]);
});
addEventListener("message", e => {
  if (e.data.type !== "streamlit:render") return;
  args = e.data.args;
  ready.then(renderArgs);
});
send("streamlit:componentReady", {apiVersion: 1});
new ResizeObserver(() => {
  const height = document.body.scrollHeight;
  if (height) send("streamlit:setFrameHeight", {height});
}).observe(document.body);
update();
