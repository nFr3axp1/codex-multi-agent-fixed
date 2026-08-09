@echo off
cd /d "%~dp0"
echo Starting codex-agent-proxy on http://127.0.0.1:8787 ... Ctrl+C to stop.
python proxy.py
pause
