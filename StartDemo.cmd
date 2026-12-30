@echo off
cd /d "%~dp0"
python kai_demo.py
if errorlevel 1 pause
