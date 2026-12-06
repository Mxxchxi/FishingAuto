FishingAuto V1.5 — Experimental game overlay

Open run.bat. Existing dependencies and V1.4 controls are unchanged.
In Live detection / Game overlay, enable Show overlay. Start selected / F8 in Preview only mode for first test, then focus FiveM and enter minigame manually.
Blue: fixed search tube ROI (not a newly detected boundary). Green: detected control bar. Pink: fish. Optional yellow: deadband. Fish/Bar coordinates are in normalized 1920x1080 space.
Show overlay and its layers can be toggled during run; save to persist. Other settings apply on next start. Overlay hides when minigame ends, focus is lost, frames become stale or F9 is pressed.
Requires Windows 10 2004+ or Windows 11, with windowed/borderless 16:9 game. If native overlay fails or its colors are seen in captured frames, overlay is disabled and diagnostic.log records why. Use Debug View as fallback. Restart to retry.
Experimental: native overlay rendering, click-through and capture behavior have not been tested on Windows. Unit tests and sample image tests ran in Linux. Use only where server rules allow automation.

--- V1.4 instructions retained below ---

FishingAuto V1.4 — FiveM (Windows)
=================================
ใช้เฉพาะเซิร์ฟเวอร์ที่อนุญาตระบบอัตโนมัติ

1. แตก ZIP ทั้งหมด (run.bat ตรวจสอบและติดตั้ง Python หากขาด)
2. เปิด run.bat — สร้าง virtual environment และติดตั้ง dependencies
3. เปิด FiveM ตั้งเกม 1920x1080 Windowed, UI เหมือนคลิป
4. เริ่มตกปลาด้วยวิธีปกติเองหนึ่งครั้ง (ยังไม่ทราบปุ่มเริ่มต้นจากคลิป)
5. กด F8 ขณะโฟกัสเกม โปรแกรมเริ่มใน Preview only: ไม่ส่งปุ่ม
6. ตรวจ Debug View: กรอบเขียวคือกรอบควบคุม, วงแดงคือปลา
7. หากตรงกับเกมและเซิร์ฟเวอร์อนุญาต ให้หยุดด้วย F9 แล้วปิด Preview only
   กด Start LIVE แล้วกลับไปโฟกัสเกม (Alt+Tab)
   ปุ่ม Start LIVE ปิด Preview ให้เอง; F9 ก่อนเปลี่ยนโหมด
8. F8 เริ่ม/พัก, F9 หยุด, เมื่อเกมไม่อยู่ foreground จะปล่อยปุ่มควบคุม

Auto Fishing: คลิกซ้ายหนึ่งครั้งเมื่อพบสัญลักษณ์ปลากินเบ็ด
Auto Minigame: คำนวณความคลาดเคลื่อน/ความเร็ว แล้วกดหรือปล่อยปุ่มควบคุม
Auto Restart: รอบถัดไปอาศัยระบบตกปลาต่อเนื่องของเกมที่เห็นในคลิป
  หากต้องเริ่มด้วยปุ่ม ให้ตั้ง Start key เอง (A-Z, 0-9, LMB, SPACE)
  ปล่อยว่างเป็นค่าเริ่มต้นเพื่อไม่ส่งปุ่มที่ยังไม่ทราบ
Auto Recovery: ปล่อยปุ่มควบคุม เมื่อไม่พบตำแหน่งหรือ timeout;
  รอเกมกลับสู่สถานะที่รู้จัก ไม่กดสุ่มหรือเลี่ยงระบบป้องกันเกม
Statistics: Success ยืนยันจากข้อความตกได้แล้ว; Unknown = ไม่พบผลลัพธ์
  Failed ยืนยันจากหน้าจอปลาหลุด
  สถิตินับต่อการกดเริ่มหนึ่ง session; ไม่เก็บสถิติข้าม session
Settings: Save settings บันทึก config.json; เปลี่ยนค่าขณะหยุด
การปิด Auto Restart จะหยุดตัวโปรแกรมหลังจบรอบ ไม่ยกเลิกการตกปลาของเกม

การทดสอบแบบ offline ไม่ส่งปุ่ม:
.venv\Scripts\python.exe replay.py "C:\path\to\video.mp4" --show
ESC เพื่อออก; --every 12 คืออ่านตัวอย่างทุก 12 เฟรม
ผลทดสอบล่าสุดอยู่ใน CHANGELOG_V1.3.txt

ข้อจำกัด: ตรวจภาพที่ตำแหน่งอ้างอิง 1920x1080 จากคลิปสองคลิป
อาจต้องปรับ template หาก HUD เปลี่ยน, มี scaling, สี/ตำแหน่งเปลี่ยน
ยังไม่ได้ทดสอบการส่งปุ่ม, ฟิสิกส์การควบคุม, GUI บน Windows หรือเกมจริง
Preview only เปิดเป็นค่าเริ่มต้นเพื่อตรวจสอบก่อนใช้งาน

หากไม่ทำงาน ให้ส่ง diagnostic.log ที่อยู่ในโฟลเดอร์โปรแกรม พร้อมภาพ GUI
SendInput accepted หมายถึง Windows รับคำสั่ง ไม่ได้ยืนยันว่าเกมตอบสนอง

V1.4: เปิด Advanced settings เพื่อปรับระยะเวลากด ปรับการคาดการณ์ และ threshold แยกตามสถานะ
ค่าเริ่มต้นเหมือน V1.3; F9 ก่อนแก้ค่า แล้ว Save settings และเริ่มใหม่
Target FPS 240 เป็นเพียงเป้าหมาย ไม่รับประกันความเร็วจริง
ใช้ Restore advanced defaults เพื่อคืนค่าขั้นสูง จากนั้น Save settings
