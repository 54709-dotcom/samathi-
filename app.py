import json, sqlite3, tempfile
from pathlib import Path
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

FILES = {}

FILES['player/index.html'] = r'''<!doctype html>
<html lang="th">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header>
  <h1>เสียงสำหรับช่วงเวลาโฟกัส</h1>
  <p>เลือกเสียง ผสมในแบบของคุณ แล้วเริ่มทีละรอบ</p>
  <button id="play" class="big">▶ เริ่มฟังเลย</button>
  <canvas id="wave" width="900" height="120" aria-label="ภาพคลื่นเสียง"></canvas>
</header>
<section>
  <h2>ชุดเสียงสำเร็จรูป</h2>
  <div id="presets" class="chips"></div>
  <div id="favs" class="chips"></div>
</section>
<section>
  <h2>ผสมเสียง</h2>
  <div id="mixer"></div>
  <label class="row"><span>ความดังรวม</span><input id="master" type="range" max="100" value="60"></label>
  <div class="save"><input id="favName" placeholder="ตั้งชื่อเสียงโปรด" aria-label="ชื่อเสียงโปรด"><button id="save">บันทึก</button></div>
</section>
<div class="two">
  <section>
    <h2>โพโมโดโร</h2>
    <p id="phase">โฟกัส</p><output id="pomo">25:00</output>
    <button id="pomoStart">เริ่มจับเวลา</button> <button id="pomoReset">รีเซ็ต</button>
  </section>
  <section>
    <h2>ปิดเสียงอัตโนมัติ</h2>
    <div class="chips"><button data-min="15">15 นาที</button><button data-min="30">30 นาที</button><button data-min="60">60 นาที</button><button data-min="0">ยกเลิก</button></div>
    <output id="sleep">ปิดอยู่</output>
  </section>
</div>
<small>ผลของบินอรัลบีตส์ต่อสมาธิยังไม่มีข้อสรุปชัดเจน และแต่ละคนอาจรู้สึกต่างกัน</small>
<script src="player.js"></script>
</body>
</html>
'''

FILES['player/style.css'] = r''':root{--navy:#0d2b66;--blue:#2563eb;--violet:#6d28d9;--sky:#dde9ff}
*{box-sizing:border-box}
body{margin:0;font-family:"Sarabun","Noto Sans Thai",sans-serif;color:var(--navy);background:#eef3ff}
header{padding:24px;border-radius:24px;color:#fff;background:linear-gradient(120deg,var(--navy),var(--blue))}
h1{margin:0;font-size:2rem}
h2{margin:0 0 12px;font-size:1.15rem}
section{background:#fff;border-radius:16px;padding:18px;margin:14px 0}
canvas{display:block;width:100%;height:100px;margin-top:12px}
button{font:inherit;cursor:pointer;border:0;border-radius:99px;padding:8px 16px;background:var(--sky);color:var(--navy)}
button.on,button.big{background:linear-gradient(90deg,var(--violet),var(--blue));color:#fff}
button.big{font-size:1.2rem;padding:12px 30px;border:1px solid #fff}
button:focus-visible,input:focus-visible{outline:3px solid #f59e0b}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px}
.row{display:grid;grid-template-columns:140px 1fr;align-items:center;gap:12px;margin:10px 0}
input[type=range]{width:100%;accent-color:var(--blue)}
.save{display:flex;gap:8px}
.save input{flex:1;font:inherit;border:1px solid #b8c9f0;border-radius:99px;padding:8px 14px}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}
.two section{margin:0}
output{display:block;font-size:2rem;margin:8px 0}
small{display:block;padding:12px 4px}
'''

FILES['player/player.js'] = r'''const $ = id => document.getElementById(id);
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
'''

FILES['player/presets.json'] = r'''{
 "อ่านหนังสือ": {"mix": {"pink": 40, "binaural": 25}, "beat": 10},
 "ทำงาน": {"mix": {"brown": 40, "binaural": 25}, "beat": 18},
 "พักผ่อน": {"mix": {"brown": 45, "pink": 15}, "beat": 10},
 "Beta โฟกัส": {"mix": {"binaural": 35}, "beat": 18},
 "Alpha ผ่อนคลาย": {"mix": {"binaural": 35}, "beat": 10},
 "Theta สงบใจ": {"mix": {"binaural": 35}, "beat": 6},
 "Delta ก่อนนอน": {"mix": {"binaural": 35}, "beat": 2.5},
 "Gamma ตื่นตัว": {"mix": {"binaural": 30}, "beat": 40}
}
'''

FILES['schema.sql'] = r'''CREATE TABLE IF NOT EXISTS favorites(
  id TEXT PRIMARY KEY, user TEXT, name TEXT, mix TEXT);
CREATE TABLE IF NOT EXISTS ratings(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT, sound TEXT,
  score INTEGER CHECK(score BETWEEN 1 AND 5),
  created TEXT DEFAULT CURRENT_TIMESTAMP);
'''

ROOT = Path(tempfile.gettempdir()) / "mindwave_app"
for name, text in FILES.items():
    (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / name).write_text(text, encoding="utf-8")
st.set_page_config(page_title="MindWave", page_icon="🧠", layout="wide")
player = components.declare_component("mindwave", path=str(ROOT / "player"))
PRESETS = json.loads((ROOT / "player/presets.json").read_text(encoding="utf-8"))

def query(sql, args=()):
    con = sqlite3.connect(ROOT / "mindwave.db")
    try:
        with con:
            return con.execute(sql, args).fetchall()
    finally:
        con.close()

for stmt in (ROOT / "schema.sql").read_text(encoding="utf-8").split(";"):
    if stmt.strip():
        query(stmt)

st.sidebar.title("🧠 MindWave")
st.sidebar.caption("Focus · Relax · Be Your Best")
user = st.sidebar.text_input("ชื่อเล่นของคุณ", "guest").strip() or "guest"
st.sidebar.info("ใส่หูฟังเมื่อฟังบินอรัลบีตส์ และเปิดเสียงเบา ๆ")

listen, quiz, favs, stats = st.tabs(["🎧 ฟังเสียง", "📝 แบบทดสอบ", "⭐ รายการโปรด", "📊 ความพึงพอใจ"])

with listen:
    saved = [{"name": n, **json.loads(m)} for n, m in
             query("SELECT name, mix FROM favorites WHERE user=?", (user,))]
    event = player(favorites=saved, apply=st.session_state.get("apply"),
                   key="player", default=None)
    if event and event["id"] != st.session_state.get("last_event"):
        st.session_state.last_event = event["id"]
        query("INSERT OR IGNORE INTO favorites VALUES(?,?,?,?)",
              (event["id"], user, event["name"], json.dumps(event["mix"])))
        st.rerun()

with quiz:
    QUESTIONS = {
        "ตอนนี้คุณกำลังจะทำอะไร": {"อ่านหนังสือ": "อ่านหนังสือ", "ทำงาน": "ทำงาน", "พักผ่อน": "พักผ่อน", "นอน": "Delta ก่อนนอน"},
        "ตอนนี้คุณรู้สึกอย่างไร": {"ง่วง": "Gamma ตื่นตัว", "ว้าวุ่น": "Alpha ผ่อนคลาย", "เครียด": "Theta สงบใจ", "ปกติ": None},
        "รอบตัวคุณมีเสียงรบกวนไหม": {"เสียงดัง": "ทำงาน", "มีบ้าง": "อ่านหนังสือ", "เงียบ": None},
    }
    with st.form("quiz"):
        answers = [opts[st.radio(q, list(opts), horizontal=True)] for q, opts in QUESTIONS.items()]
        if st.form_submit_button("ดูเสียงที่แนะนำ"):
            # คำตอบข้อแรกมีน้ำหนัก 2 คะแนน ข้ออื่น 1 คะแนน
            score = {}
            for weight, a in zip((2, 1, 1), answers):
                if a:
                    score[a] = score.get(a, 0) + weight
            st.session_state.result = max(score, key=score.get)
    if result := st.session_state.get("result"):
        st.success(f"เสียงที่แนะนำ: {result}")
        if st.button("ใช้ชุดเสียงนี้"):
            n = (st.session_state.get("apply") or {}).get("nonce", 0) + 1
            st.session_state.apply = {"name": result, "nonce": n}
            st.rerun()
    if st.session_state.get("apply"):
        st.caption("ตั้งค่าชุดเสียงแล้ว กลับไปแท็บ “ฟังเสียง” แล้วกดเล่น")

with favs:
    rows = query("SELECT id, name FROM favorites WHERE user=?", (user,))
    if not rows:
        st.write("ยังไม่มีรายการโปรด ปรับเสียงในแท็บ “ฟังเสียง” แล้วกดบันทึก")
    else:
        names = dict(rows)
        pick = st.selectbox("รายการที่บันทึกไว้", list(names), format_func=names.get)
        if st.button("ลบรายการนี้"):
            query("DELETE FROM favorites WHERE id=?", (pick,))
            st.rerun()

with stats:
    sound = st.selectbox("คุณเพิ่งฟังเสียงอะไร", ["เสียงขาว", "เสียงชมพู", "เสียงบราวน์", "บินอรัลบีตส์", "เสียงผสม"])
    score = st.slider("ความพึงพอใจ", 1, 5, 4)
    if st.button("ส่งคะแนน"):
        query("INSERT INTO ratings(user, sound, score) VALUES(?,?,?)", (user, sound, score))
        st.toast("บันทึกคะแนนแล้ว")
    data = pd.DataFrame(query("SELECT sound, score FROM ratings WHERE user=?", (user,)),
                        columns=["เสียง", "คะแนน"])
    if data.empty:
        st.write("ยังไม่มีคะแนน ส่งคะแนนแรกเพื่อดูกราฟ")
    else:
        st.subheader("คะแนนเฉลี่ยของแต่ละเสียง")
        st.bar_chart(data.groupby("เสียง")["คะแนน"].mean())
