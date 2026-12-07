@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
title FishingAuto - Automatic Setup
set "STEP=Project files"
echo ==========================================
echo   FishingAuto - Check / Install / Run
echo ==========================================
for %%F in (main.py detector.py requirements.txt requirements-input.txt) do (
    if not exist "%%F" (
        echo [ERROR] Missing %%F. Put this BAT beside main.py.
        goto fail
    )
)
set "STEP=Python environment"
set "VENV=.venv"
call :check_venv
if not errorlevel 1 goto dependencies
if not exist ".venv" goto find_python
rem Preserve an existing broken environment instead of deleting it.
set "VENV=.venv-auto"
call :check_venv
if not errorlevel 1 goto dependencies
if exist "%VENV%" (
    echo [ERROR] Rename the broken .venv-auto folder and retry.
    goto fail
)
:find_python
set "PYEXE="
for %%V in (3.13 3.12 3.11 3.10) do if not defined PYEXE call :try_python py -%%V
for %%V in (313 312 311 310) do if not defined PYEXE call :try_python "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
for /f "delims=" %%P in ('where python.exe 2^>nul ^| findstr /i /v "WindowsApps"') do if not defined PYEXE call :try_python "%%P"
if defined PYEXE goto make_venv
set "STEP=Download and install Python"
echo [INSTALL] Python 3.13 x64 with pip and Tkinter...
set "INSTALLER=%TEMP%\FishingAuto-python-3.13.17-amd64.exe"
set "PYTARGET=%LOCALAPPDATA%\Programs\Python\FishingAuto313"
set "PYURL=https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe"
set "PYHASH=5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190"
if exist "%PYTARGET%\python.exe" call :try_python "%PYTARGET%\python.exe"
if defined PYEXE goto make_venv
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri $env:PYURL -OutFile $env:INSTALLER; if ((Get-FileHash -Algorithm SHA256 -LiteralPath $env:INSTALLER).Hash -ne $env:PYHASH) { throw 'Python installer SHA256 mismatch' }"
if errorlevel 1 goto fail
start "" /wait "%INSTALLER%" /quiet InstallAllUsers=0 TargetDir="%PYTARGET%" PrependPath=0 Include_launcher=0 Include_pip=1 Include_tcltk=1 Include_test=0 Include_doc=0 Include_dev=0
if errorlevel 1 goto fail
call :try_python "%PYTARGET%\python.exe"
if not defined PYEXE goto fail
del /q "%INSTALLER%" >nul 2>&1
:make_venv
set "STEP=Create virtual environment"
echo [OK] Python: %PYEXE%
"%PYEXE%" -m venv "%VENV%"
if errorlevel 1 goto fail
call :check_venv
if errorlevel 1 goto fail
:dependencies
set "VPY=%CD%\%VENV%\Scripts\python.exe"
echo [OK] Virtual environment: %VENV%
set "STEP=pip"
"%VPY%" -m pip --version
if not errorlevel 1 goto packages
"%VPY%" -m ensurepip --upgrade
if errorlevel 1 goto fail
:packages
set "STEP=Install missing Python packages"
echo [CHECK] OpenCV, NumPy, MSS, Pillow from requirements.txt
"%VPY%" -m pip --disable-pip-version-check install --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
set "STEP=Install keyboard input libraries"
"%VPY%" -m pip --disable-pip-version-check install -r requirements-input.txt
if errorlevel 1 goto fail
"%VPY%" -m pip check
if errorlevel 1 goto fail
set "STEP=Import test"
"%VPY%" -c "import cv2,numpy,mss,tkinter; from PIL import Image,ImageTk; print('[OK] All imports passed')"
if not errorlevel 1 goto ready
rem OpenCV may require the Microsoft Visual C++ runtime on a clean Windows install.
"%VPY%" -c "import cv2" >nul 2>&1
if not errorlevel 1 goto fail
set "STEP=Microsoft Visual C++ runtime"
echo [INSTALL] Attempting Microsoft Visual C++ x64 Redistributable repair...
set "VCINSTALLER=%TEMP%\FishingAuto-vc_redist.x64.exe"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri 'https://aka.ms/vc14/vc_redist.x64.exe' -OutFile $env:VCINSTALLER; $s=Get-AuthenticodeSignature -LiteralPath $env:VCINSTALLER; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'Microsoft Corporation') { throw 'Microsoft installer signature verification failed' }; $p=Start-Process -FilePath $env:VCINSTALLER -ArgumentList '/install','/quiet','/norestart' -Wait -PassThru; exit $p.ExitCode"
set "VCRESULT=%ERRORLEVEL%"
if "%VCRESULT%"=="3010" (
    echo [NOTICE] Restart Windows and run this BAT again.
    pause
    exit /b 3010
)
if not "%VCRESULT%"=="0" if not "%VCRESULT%"=="1638" goto fail
del /q "%VCINSTALLER%" >nul 2>&1
set "STEP=Import test after runtime install"
"%VPY%" -c "import cv2,numpy,mss,tkinter; from PIL import Image,ImageTk; print('[OK] All imports passed')"
if errorlevel 1 goto fail
:ready
set "STEP=Keyboard input imports"
"%VPY%" -c "import pyautogui,pydirectinput,pynput.keyboard; print('[OK] Keyboard input libraries available')"
if errorlevel 1 goto fail
set "STEP=Detection asset integrity"
"%VPY%" detector.py
if errorlevel 1 goto fail
echo [OK] Setup complete.
if /i "%~1"=="--check-only" exit /b 0
set "STEP=Launch FishingAuto"
echo [RUN] Starting FishingAuto...
"%VPY%" main.py
if errorlevel 1 goto fail
exit /b 0
:check_venv
if not exist "%VENV%\Scripts\python.exe" exit /b 1
"%VENV%\Scripts\python.exe" -c "import sys,struct,tkinter,venv; assert sys.version_info[:2] in [(3,10),(3,11),(3,12),(3,13)] and struct.calcsize('P')==8" >nul 2>&1
exit /b %ERRORLEVEL%
:try_python
for /f "delims=" %%P in ('call "%~1" %2 -c "import sys,struct,tkinter,venv; assert sys.version_info[:2] in [(3,10),(3,11),(3,12),(3,13)] and struct.calcsize('P')==8; print(sys.executable)" 2^>nul') do if exist "%%P" set "PYEXE=%%P"
exit /b 0
:fail
echo.
echo [ERROR] Step failed: %STEP%
echo Check the error above, internet connection, and Windows permissions.
echo No project files or existing virtual environments were deleted.
pause
exit /b 1
