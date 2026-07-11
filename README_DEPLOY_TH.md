# วิธีนำโปรเจค Egg Sorter ขึ้นเว็บจริง

## Overview

- [สรุป](#สรุป)
- [ตั้งค่าบน Hosting](#ตั้งค่าบน-hosting)
- [คำสั่ง Build และ Start](#คำสั่ง-build-และ-start)
- [รันในเครื่องตัวเอง](#รันในเครื่องตัวเอง)
- [รันด้วย run.sh](#รันด้วย-runsh)
- [บัญชี Login สำหรับ Dev](#บัญชี-login-สำหรับ-dev)
- [ไฟล์รูปและ Avatar](#ไฟล์รูปและ-avatar)
- [ฐานข้อมูล](#ฐานข้อมูล)

## สรุป

[Overview](#overview)

ไฟล์ชุดนี้ถูกปรับให้พร้อม deploy มากขึ้นแล้ว โดยแก้หลัก ๆ ที่ `eggsorter/settings.py`, `requirements.txt`, `build.sh`, `.gitignore`, `.env.example` และ `Procfile`

## ตั้งค่าบน Hosting

[Overview](#overview)

Environment Variables ที่ต้องมี:

```text
SECRET_KEY=สร้างค่าใหม่ อย่าใช้ค่าที่เคยอยู่ใน settings.py
DEBUG=False
DATABASE_URL=ค่า PostgreSQL connection string
ALLOWED_HOSTS=your-app.onrender.com หรือโดเมนจริง
CSRF_TRUSTED_ORIGINS=https://your-app.onrender.com หรือ https://โดเมนจริง
```

Environment Variables สำหรับ production security:

```text
SECURE_SSL_REDIRECT=True
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=True
SECURE_HSTS_PRELOAD=True
```

ถ้าใช้ Render ค่า `RENDER_EXTERNAL_HOSTNAME` จะถูกเติมให้อัตโนมัติ และ `settings.py` จะเพิ่มเข้า `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` ให้เอง

## คำสั่ง Build และ Start

[Overview](#overview)

Build Command:

```bash
./build.sh
```

Start Command:

```bash
gunicorn eggsorter.wsgi:application
```

## รันในเครื่องตัวเอง

[Overview](#overview)

```bash
cd Egg/eggsorter
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

ตอนรันในเครื่อง ถ้าไม่ได้ตั้ง `RENDER` และไม่ได้ตั้ง `DEBUG` ระบบจะถือว่าเป็นโหมดพัฒนา (`DEBUG=True`) ให้เอง

## รันด้วย run.sh

[Overview](#overview)

ใช้คำสั่งนี้จาก root ของโปรเจค:

```bash
./run.sh
```

ค่าเริ่มต้นจะเปิดเว็บที่:

```text
http://127.0.0.1:8000/
```

ปรับ host/port ได้ด้วย environment variables:

```bash
HOST=0.0.0.0 PORT=8080 ./run.sh
```

ตัวเลือกที่มี:

```bash
SKIP_INSTALL=1 ./run.sh
SKIP_MIGRATE=1 ./run.sh
CREATE_DEV_ADMIN=0 ./run.sh
DEV_ADMIN_USERNAME=myadmin DEV_ADMIN_PASSWORD=mypassword ./run.sh
RUN_COLLECTSTATIC=1 ./run.sh
PYTHON_BIN=python3.14 ./run.sh
```

## บัญชี Login สำหรับ Dev

[Overview](#overview)

เมื่อรันด้วย `./run.sh` ระบบจะสร้างหรืออัปเดตบัญชี local development ให้อัตโนมัติ:

```text
Username: admin
Password: admin
```

บัญชีนี้ใช้สำหรับรันในเครื่องเท่านั้น เพราะ command `ensure_dev_admin` จะข้ามอัตโนมัติเมื่อ `DEBUG=False` ยกเว้นสั่ง `--allow-production` เอง

ถ้าต้องการปิดการสร้างบัญชีนี้:

```bash
CREATE_DEV_ADMIN=0 ./run.sh
```

ถ้าต้องการเปลี่ยน username/password:

```bash
DEV_ADMIN_USERNAME=myadmin DEV_ADMIN_PASSWORD=mypassword ./run.sh
```

## ไฟล์รูปและ Avatar

[Overview](#overview)

โปรเจคมี `MEDIA_ROOT` สำหรับไฟล์อัปโหลด เช่น avatar ถ้า deploy บน hosting ที่ filesystem ไม่ถาวร ไฟล์อัปโหลดอาจหายหลัง restart/redeploy ควรใช้ Persistent Disk หรือบริการเก็บไฟล์ เช่น S3-compatible storage เมื่อต้องใช้งานจริงระยะยาว

## ฐานข้อมูล

[Overview](#overview)

ไฟล์ `db.sqlite3` ไม่ควรเอาขึ้น production ถ้าต้องการข้อมูลเดิมจากเครื่องไปยัง PostgreSQL ให้ export/import ด้วยคำสั่ง Django เช่น:

```bash
python manage.py dumpdata --exclude auth.permission --exclude contenttypes > data.json
python manage.py loaddata data.json
```
