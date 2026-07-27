@echo off
title Voice Cloner  -  KEEP THIS WINDOW OPEN
cd /d E:\realtime-voice-changer

echo.
echo   ================================================
echo      VOICE CLONER
echo      Keep this window open while you use the app.
echo      App:  http://127.0.0.1:8000
echo   ================================================
echo.

REM Free port 8000 if an old server is stuck on it
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1

REM Open the browser once, after the server has had time to boot (runs hidden)
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep 15; Start-Process 'http://127.0.0.1:8000'"

:loop
echo   [%date% %time%]  Starting server...
".venv-engine\Scripts\python.exe" app\server.py
echo.
echo   Server stopped. Restarting in 3s...  (close this window to quit for good)
timeout /t 3 /nobreak >nul
goto loop
