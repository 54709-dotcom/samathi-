# MindWave — เว็บไซต์คลื่นเสียง

## โครงสร้าง
- `app.py` (Python) หน้าเว็บ แบบทดสอบ รายการโปรด กราฟ
- `player/index.html`, `style.css`, `player.js` (HTML, CSS, JavaScript) เครื่องเล่นเสียง
- `player/presets.json` (JSON) ชุดเสียง
- `schema.sql` (SQL) ตารางฐานข้อมูล SQLite
- `.streamlit/config.toml` (TOML) ธีมสี

## รันในเครื่อง
    pip install -r requirements.txt
    streamlit run app.py

## ขึ้นออนไลน์
1. สร้าง repository ใน GitHub แล้วอัปโหลดไฟล์ทั้งหมด โดยคงโฟลเดอร์ไว้ตามเดิม
2. เข้า share.streamlit.io เลือก repository และไฟล์ `app.py`

หมายเหตุ: ฐานข้อมูลบน Streamlit Cloud อาจถูกล้างเมื่อแอปเริ่มใหม่
และ “ชื่อเล่น” ใช้แยกข้อมูลเท่านั้น ไม่ใช่ระบบล็อกอิน
