@echo off
cd /d "%~dp0"
echo Starting Case Intelligence ^& Precedent Finder on http://127.0.0.1:8000 ...
start "" "http://127.0.0.1:8000"
python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
pause
