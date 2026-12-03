# Changelog

บันทึกการอัปเดตของ Line Football Bot — เรียงจากล่าสุดไปเก่า

## 2026-12-03 — เพิ่ม wake word "โคย"

### เพิ่ม
- เพิ่มคำ `-- โคย --` ใน `DELAYED_WAKE_WORDS` (`app/utils/constants.py`) ให้ทำงานเหมือน `-- ได้รม --` / `-- เห็ด --` (บอตสุ่มเลือกผลลัพธ์แล้วส่งหลังดีเลย์ 4 นาที)

## 2026-11-13 — เพิ่มคลังคำทักทาย 15 ประโยค

### เปลี่ยนแปลง
- เพิ่มประโยคทักทายอีก 15 ประโยค รวมเป็น **22 ประโยค** ใน `MONING_GREETINGS` (`app/utils/constants.py`) — การวน "ใช้ครบก่อนเริ่มรอบใหม่" ยังทำงานเหมือนเดิม (วนครบ 22 ครั้งจึงเริ่มรอบใหม่)

## 2026-11-13 — "มอนิ่ง" เว้นวันเสาร์-อาทิตย์

### เปลี่ยนแปลง
- "มอนิ่ง" จะไม่ส่งคำทักทาย (และผลลัพธ์ต่อท้าย) ในวันเสาร์และอาทิตย์ โดยนับตามเวลากรุงเทพฯ ณ เวลาส่งจริง (หลังดีเลย์ 4 นาที) — วันหยุดสุดสัปดาห์จะถูกข้ามเงียบ ๆ และ rotation ดำเนินต่อในวันจันทร์
- เพิ่ม `_is_weekend()` ใน `app/services/morning_greeting.py` โดย `pick_moning_greeting()` จะคืนค่า `None` ในวันเสาร์/อาทิตย์

## 2026-11-10 — ผลลัพธ์ต่อท้าย "มอนิ่ง" วนไม่ซ้ำ

### เปลี่ยนแปลง
- ผลลัพธ์คำสั่งต่อท้ายคำทักทาย (`ตาราง` / `ดาวซัลโว` / `โปรแกรม <ทีมโปรด>`) เปลี่ยนจากสุ่มอิสระทุกวัน เป็น **วนครบทั้ง 3 อย่างก่อนจึงเริ่มรอบใหม่** เหมือนประโยคทักทาย
- เพิ่ม state การวนคำสั่งใน Supabase (`sent_events` key `moning_command_used_*`) พร้อมฟังก์ชัน `pick_moning_command()` / `commit_moning_command()` ใน `app/services/morning_greeting.py`
- กัน `cleanup_sent_events_db()` ไม่ให้ลบ rotation key `moning_command_used_%`
- ทีมใน `โปรแกรม <ทีม>` ที่ต่อท้ายคำทักทายเปลี่ยนจากสุ่มอิสระเป็น **วนครบ 4 ทีมโปรด (ไก่/หงส์/ปืน/สาลิกา) ก่อนเริ่มรอบใหม่** พร้อม state ใน Supabase (`sent_events` key `moning_team_used_*` และกัน `cleanup_sent_events_db()` ไม่ให้ลบ)

## 2026-11-09 — "มอนิ่ง" สุ่มแสดงคำสั่งต่อจากคำทักทาย

### เปลี่ยนแปลง
- หลังส่งคำทักทายยามเช้า บอตจะสุ่มแสดงผลลัพธ์คำสั่งอีก 1 อย่างต่อท้าย:
  - 🏆 `บอตเว้ย ตาราง`
  - 🥾 `บอตเว้ย ดาวซัลโว`
  - 🦅 `บอตเว้ย โปรแกรม <ทีมโปรด>` (5 นัดถัดไป สุ่มจาก ไก่/หงส์/ปืน/สาลิกา)
- เพิ่ม `pick_moning_command()` ใน `app/utils/helpers.py` (สุ่มจาก `ตาราง` / `โปรแกรม <ทีม>` / `ดาวซัลโว`)
- ถ้าคำสั่งสุ่มล้มเหลว (เช่น football API ขัดข้อง) บอตยังคงส่งคำทักทายอย่างเดียวได้ตามปกติ

## 2026-11-09 — Wake word "มอนิ่ง" ตอบทักทายยามเช้า

### เปลี่ยนแปลง
- `-- มอนิ่ง --` ยังคงอยู่ใน `DELAYED_WAKE_WORDS` (ตอบแบบดีเลย์ 4 นาทีเหมือน `ได้รม`/`เห็ด`) แต่เปลี่ยนจากสุ่มผลบอลเป็นส่งคำทักทายยามเช้า
- เมื่อผู้ใช้พิมพ์ `มอนิ่ง` บอตจะส่งคำทักทายยามเช้าแบบสุ่มจาก 7 ประโยคหลังดีเลย์ 4 นาที:
  - จำกัด **วันละ 1 ประโยค** (นับตามวันกรุงเทพฯ รีเซ็ตทุกเที่ยงคืน) — พิมพ์เกิน 1 ครั้งในวันเดียวกันจะไม่ส่งซ้ำ
  - ใช้ **ครบทั้ง 7 ประโยค** ก่อนจึงเริ่มรอบสุ่มใหม่ (ไม่ซ้ำจนกว่าจะใช้ครบ)
- เพิ่ม `app/services/morning_greeting.py` และ state การวนประโยคใน Supabase (`sent_events` key `moning_used_*`)

### แก้ไข
- กัน `cleanup_sent_events_db()` ไม่ให้ลบ rotation key `moning_used_%` (ไม่เช่นนั้น state จะถูกรีเซ็ตทุก 24 ชม.)

## 2026-10-29 — เพิ่ม wake word "เห็ด" และ "มอนิ่ง"

### เพิ่ม
- เพิ่มคำ `-- เห็ด --` และ `-- มอนิ่ง --` ใน `DELAYED_WAKE_WORDS` ให้ทำงานเหมือน `-- ได้รม --` (บอตสุ่มเลือกผลลัพธ์แล้วส่งหลัง 4 นาที)

## 2026-09-30 — Wake word "ได้รม" สุ่มเลือกผลลัพธ์

### เปลี่ยนแปลง
- เมื่อผู้ใช้พิมพ์ `-- ได้รม --` บอตจะ **สุ่มเลือก** 1 ใน 4 ผลลัพธ์แล้วส่งหลัง 4 นาที (ไม่ตอบทันที):
  - 🏆 `ตาราง`
  - 📅 `โปรแกรม`
  - 🦅 `โปรแกรม <ทีมโปรด>` (5 นัดถัดไปของทีมสุ่มจาก Arsenal/Liverpool/Newcastle/Tottenham)
  - 🥾 `ดาวซัลโว`
- เพิ่ม `pick_random_delayed_command()` ใน `app/utils/helpers.py`

## 2026-09-26 — Wake word "ได้รม" ตอบกลับแบบดีเลย์ 4 นาที

### เพิ่ม
- เพิ่ม wake word `-- ได้รม --` เมื่อผู้ใช้พิมพ์คำนี้ บอตจะประมวลผลคำสั่ง **หลังเวลา 4 นาที** แทนการตอบทันที
  - ค่าปรับแก้ได้ที่ `DELAYED_WAKE_WORDS` และ `DELAYED_RESPONSE_MINUTES` ใน `app/utils/constants.py`
  - ใช้ `push_message` แทน `reply_message` เพราะ reply token ของ LINE หมดอายุเกิน 4 นาที
- เพิ่ม `push_to()` ใน `app/services/line_service.py` สำหรับส่งข้อความไปยัง group/room/user เดียว

### แก้ไข
- **แก้ปัญหาครบ 4 นาทีแล้วบอตเงียบ**: เดิมงานดีเลย์เก็บในหน่วยความจำ (APScheduler in-process) ซึ่งหายไปเมื่อ Render free tier สลีป/restart จึงไม่มีข้อความส่งกลับ
  - เปลี่ยนมา **persist** คำสั่งลงตาราง `delayed_commands` ใน Supabase และเพิ่ม endpoint `/cron/delayed` ให้ external scheduler (เช่น cron-job.org) ping ทุกนาทีเพื่อส่งคำสั่งที่ถึงเวลา
  - ใช้กลไก claim (`status: pending → sent`) กันส่งซ้ำระหว่าง in-process scheduler กับ cron
  - ต้องสร้างตารางด้วย `db/delayed_commands.sql` ก่อน และตั้ง cron-job.org ไปที่ `<BASE_URL>/cron/delayed`
- ลบข้อความยืนยันทันที (`reply_message`) ออก — บอตทำงานเงียบๆ ตามเดิม

## 2026-08-21 — ส่งภาพ Dome FC แบบรายภาพ (self-healing) + กัน cleanup ลบ key

### เปลี่ยนแปลง
- ปรับ `app/jobs/dome_fc.py` ให้ติดตามการส่งแบบ **รายภาพ** (`dome_fc_image_<index>`) แทนรายวัน (`dome_fc_greeting_<date>`) — ภาพไหนยังไม่ส่งจะถูกตามส่งในรันถัดไปอัตโนมัติ (self-healing)
- ขยายวันสุดท้ายแคมเปญเป็น **23 ส.ค.** (+2 วัน grace สำหรับ catch-up)

### แก้ไข
- แก้ `cleanup_sent_events_db()` ใน `app/repositories/supabase_client.py` ไม่ให้ลบ key ที่ขึ้นต้นด้วย `dome_fc_image_%` (เดิม cleanup ทุก 24 ชม. ลบ key เหล่านี้ ทำให้ภาพถูกส่งซ้ำทั้งหมด)


## 2026-08-20 — แคมเปญ Dome FC ปิดฉาก (วันสุดท้าย 21 ส.ค.)

### เพิ่ม
- ส่งภาพ Dome FC ใบที่ **19** และ **20** พร้อมกันในวันสุดท้ายของแคมเปญ (21 ส.ค.)
- ข้อความพิเศษต้อนรับพรีเมียร์ลีกในวันสุดท้าย ต่อท้ายคำทักทายตอนเช้า:
  > ⚽🔥 พรีเมียร์ลีกกลับมาแล้ว! เตรียมมันส์ครบทุกแมตช์ เริ่มวันนี้

### เปลี่ยนแปลง
- ปรับโครงสร้าง `app/jobs/dome_fc.py` ให้รองรับการส่งหลายภาพต่อวันผ่าน helper `_day_indices_for(today_date)`
- หลัง 21 ส.ค. โค้ดคืนค่าลิสต์ว่าง = ไม่มีการ์ด Dome FC อีกต่อไป (ปิดแคมเปญ)

### แก้ไข
- ฟื้นฟูการส่งภาพ Dome FC ในคำทักทายตอนเช้าที่หายไป (BASE_URL normalization)

### Commits
- `a1c5720` feat: add premier league kickoff message on final dome fc day
- `54c4f01` feat: send dome fc images 19 and 20 together on final day
- `7f4c554` fix: restore Dome FC image in morning greeting

## 2026-08-19
- `d019cc1` feat: extend dome fc greeting to aug 21 to retry missed image
- `8b72079` fix: force https for image urls, handle broadcast timeout, and fix test assertions

## 2026-08-18
- `a01b3ad` fix: multiple critical and minor bugs, update help text

## 2026-08-12
- `11a9f86` feat: switch goal notifications to silent tracking and add red card alerts

## 2026-07-29
- `8054be2` feat: add Dome FC morning greeting images and job

## 2026-07-06
- `5bcc925` fix: limit startup greeting check to 08:00-09:59 BKK window only
- `213cf70` Update morning greeting to show only greeting and top scorers

## 2026-07-01
- `fa62d6f` feat: disable live score alerts for WC 26 (LIVE_SCORE_WC_DISABLED=True)

## 2026-06-29
- `97a5c07` Update free TV schedule for Round of 32 (ThairathSport)
