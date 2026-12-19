@echo off
title WedWise AI Launcher
echo Starting WedWise AI Backend (FastAPI + OR-Tools) on http://127.0.0.1:8000 ...
start "WedWise AI Backend" cmd /k "cd /d "%~dp0backend" && .venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload"

echo Starting WedWise AI Frontend (React + Vite) on http://localhost:5173 ...
start "WedWise AI Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo Both servers launched! Open http://localhost:5173 in your browser.
pause
