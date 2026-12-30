@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
.venv\Scripts\python.exe -c "import starlette,uvicorn" 2>nul
if errorlevel 1 .venv\Scripts\python.exe -m pip install -r requirements-dashboard.txt
if errorlevel 1 exit /b 1
start "" http://127.0.0.1:8321/
.venv\Scripts\python.exe dashboard.py
if errorlevel 1 pause
