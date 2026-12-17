@echo off
title Phan mem dieu khien giao thong
cd /d "%~dp0"

echo Dang tat server cu (neu co)...
taskkill /F /IM python.exe >nul 2>&1

echo Dang khoi dong server, trinh duyet se tu mo sau vai giay...
start "" cmd /c "timeout /t 8 >nul & start http://127.0.0.1:8001"

".venv\Scripts\python.exe" -m uvicorn app.main:app --port 8001 --timeout-graceful-shutdown 3

echo.
echo Server da dung. Bam phim bat ky de dong cua so.
pause >nul