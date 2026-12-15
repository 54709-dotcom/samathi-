import json, sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).parent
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
