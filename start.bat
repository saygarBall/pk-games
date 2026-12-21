@echo off
chcp 65001 >nul
color 0a
title Event System Launcher

echo ==================================================
echo      กำลังเปิดระบบ... โปรดรอ 5-10 วินาที
echo ==================================================

:: เปิดเซิร์ฟเวอร์แบบซ่อนเบื้องหลัง
start /B python app.py >nul 2>&1

:: สร้างสคริปต์ Python ชั่วคราวเพื่อซ่อน Log ที่รกๆ และดึงมาเฉพาะลิงก์
echo import subprocess, re > run_tunnel.py
echo try: >> run_tunnel.py
echo     p = subprocess.Popen(['cloudflared', 'tunnel', '--url', 'http://127.0.0.1:5000'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='ignore') >> run_tunnel.py
echo     found = False >> run_tunnel.py
echo     for line in iter(p.stdout.readline, ''): >> run_tunnel.py
echo         if not found: >> run_tunnel.py
echo             m = re.search(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com', line) >> run_tunnel.py
echo             if m: >> run_tunnel.py
echo                 print('\n\n=========================================================') >> run_tunnel.py
echo                 print(' 🟢 ลิงก์สำหรับสแกนเข้าใช้งานคือ:') >> run_tunnel.py
echo                 print(' 👉 ' + m.group(0)) >> run_tunnel.py
echo                 print('=========================================================\n') >> run_tunnel.py
echo                 print('⚠️ ระบบพร้อมใช้งานแล้ว! ห้ามกากบาทปิดหน้าต่างนี้เด็ดขาด') >> run_tunnel.py
echo                 print('(คุณสามารถพับ/ย่อหน้าต่างนี้เก็บไว้ด้านล่างได้)') >> run_tunnel.py
echo                 found = True >> run_tunnel.py
echo except Exception as e: >> run_tunnel.py
echo     print('Error: ไม่พบโปรแกรม cloudflared โปรดตรวจสอบให้แน่ใจว่าวางไฟล์ไว้ถูกที่') >> run_tunnel.py

:: รันสคริปต์เพื่อแสดงลิงก์
python run_tunnel.py

:: ลบไฟล์ชั่วคราวทิ้งเมื่อปิดโปรแกรม
del run_tunnel.py