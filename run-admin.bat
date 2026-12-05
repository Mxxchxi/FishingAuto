@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
py -3 -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto py
python -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto python
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*" "%LOCALAPPDATA%\Programs\Python\FishingAuto*") do (
    if exist "%%~fD\python.exe" (
        "%%~fD\python.exe" -c "import tkinter" >nul 2>&1
        if not errorlevel 1 (
            "%%~fD\python.exe" admin_key_manager.py
            exit /b
        )
    )
)
echo Python 3 with Tkinter is required. Install it, then reopen admin.bat.
start "" "https://www.python.org/downloads/windows/"
exit /b 1
:py
py -3 admin_key_manager.py
exit /b %errorlevel%
:python
python admin_key_manager.py
exit /b %errorlevel%
