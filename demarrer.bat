@echo off
REM Lance l'API (port 8000) et l'interface (port 5173) dans deux fenetres
start "JobMatch API" /D "%~dp0backend" cmd /k ".venv\Scripts\activate.bat && python -m uvicorn app.main:app --reload --reload-include .env --port 8000"
start "JobMatch Web" /D "%~dp0frontend" cmd /k "npm run dev"
timeout /t 6 /nobreak >nul
start "" http://localhost:5173
