@echo off
title FearlessEdge Server (Cloud9 x JetBrains)
cd /d "%~dp0backend"
start "" "http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
