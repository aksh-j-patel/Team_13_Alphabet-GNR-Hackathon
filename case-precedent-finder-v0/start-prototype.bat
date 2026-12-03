@echo off
cd /d "%~dp0prototype"
echo Serving the prototype at http://localhost:8000  (Ctrl+C to stop)
start "" http://localhost:8000
python -m http.server 8000
