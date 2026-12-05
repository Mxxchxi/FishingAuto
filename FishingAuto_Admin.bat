@echo off
cd /d "%~dp0"
py -3 admin_key_manager.py
if errorlevel 1 pause
