@echo off
setlocal
cd /d "%~dp0"
py -3.12 -m venv .build-venv
if errorlevel 1 exit /b 1
".build-venv\Scripts\python.exe" -m pip install -r base_source\requirements.txt -r base_source\requirements-input.txt "pyinstaller>=6.11,<7"
if errorlevel 1 exit /b 1
".build-venv\Scripts\python.exe" build_v13.py
exit /b %errorlevel%
