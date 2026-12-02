@echo off
rem UGCW Battle AI - installer bootstrap.
rem Finds (or installs) Python 3.10, then runs installer\setup_wizard.py which does the rest.
rem Lives at the root of the release package, next to server\ and game-dll\.
setlocal EnableExtensions DisableDelayedExpansion
title UGCW Battle AI - Setup
cd /d "%~dp0"

rem ---- Python version to install when none is found -------------------------
set "PY_VERSION=3.10.11"
set "PY_TAG=3.10"
set "PY_DIRNAME=Python310"
set "PY_URL=https://www.python.org/ftp/python/%PY_VERSION%/python-%PY_VERSION%-amd64.exe"
rem ---------------------------------------------------------------------------

echo(
echo   ==================================================================
echo    UGCW BATTLE AI - SETUP
echo   ==================================================================
echo(

if not exist "%~dp0installer\setup_wizard.py" goto :not_extracted
if not exist "%~dp0server\planner_server.py" goto :not_extracted
if not exist "%~dp0game-dll\Assembly-CSharp.dll" goto :not_extracted

set "PYEXE="
call :find_python310
if defined PYEXE goto :have_python

rem ---- Another Python 3.8+ already installed? ------------------------------
set "OTHERPY="
for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "OTHERPY=%%P"
if not defined OTHERPY for /f "delims=" %%P in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "OTHERPY=%%P"
if not defined OTHERPY goto :install_python
"%OTHERPY%" -c "import sys;sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>&1
if errorlevel 1 goto :install_python
echo   Python %PY_TAG% was not found, but another Python version is installed:
"%OTHERPY%" --version
echo   The mod works with Python 3.8 or newer.
echo(
choice /c YN /n /m "  Use this Python (Y) or install Python %PY_TAG% (N)? [Y/N] "
if errorlevel 2 goto :install_python
set "PYEXE=%OTHERPY%"
goto :have_python

rem ---- Download and install Python 3.10 for the current user ----------------
:install_python
echo   Python %PY_VERSION% is needed. It will be downloaded from python.org and
echo   installed for your Windows user only (no administrator rights needed).
echo(
choice /c YN /n /m "  Download and install Python %PY_VERSION% now? [Y/N] "
if errorlevel 2 goto :no_python
set "DLDIR=%TEMP%\ugcw-ai-setup"
if not exist "%DLDIR%" mkdir "%DLDIR%"
set "PYINST=%DLDIR%\python-%PY_VERSION%-amd64.exe"
echo(
echo   Downloading %PY_URL% ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri $env:PY_URL -OutFile $env:PYINST"
if errorlevel 1 curl.exe -L --fail --silent --show-error -o "%PYINST%" "%PY_URL%"
if not exist "%PYINST%" goto :download_failed

echo   Checking the digital signature of the installer...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=Get-AuthenticodeSignature -LiteralPath $env:PYINST; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'Python Software Foundation') { exit 1 }"
if errorlevel 1 goto :bad_signature
echo   Signature OK (Python Software Foundation).

echo   Installing Python %PY_VERSION% (a progress window opens)...
"%PYINST%" /passive InstallAllUsers=0 InstallLauncherAllUsers=0 Include_launcher=1 PrependPath=1 Include_test=0 Include_doc=0 Include_tcltk=1 SimpleInstall=1
call :find_python310
if not defined PYEXE goto :install_failed
echo   Python installed: %PYEXE%
echo   (the installer file is kept in %DLDIR%; you may delete it)

rem ---- Run the setup wizard -------------------------------------------------
:have_python
echo(
echo   Using Python: %PYEXE%
"%PYEXE%" -I "%~dp0installer\setup_wizard.py" --package "%~dp0."
set "RC=%ERRORLEVEL%"
echo(
if "%RC%"=="0" (echo   Setup finished.) else (echo   Setup did not finish ^(code %RC%^).)
pause
exit /b %RC%

rem ---- Helpers ----------------------------------------------------------------
:find_python310
set "PYEXE="
for /f "delims=" %%P in ('py -%PY_TAG% -c "import sys;print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
if defined PYEXE exit /b 0
for %%D in ("%LOCALAPPDATA%\Programs\Python\%PY_DIRNAME%" "%ProgramFiles%\%PY_DIRNAME%" "%ProgramFiles(x86)%\%PY_DIRNAME%") do (
  if not defined PYEXE if exist "%%~D\python.exe" set "PYEXE=%%~D\python.exe"
)
exit /b 0

:not_extracted
echo   [!] The setup files are missing next to INSTALL.bat.
echo       Extract the WHOLE zip file first (right-click the zip ^> Extract All...),
echo       then double-click INSTALL.bat inside the extracted folder.
pause
exit /b 1

:no_python
echo   [!] Python is needed to run the AI. Setup stopped.
echo       You can also install Python yourself from https://www.python.org/downloads/
echo       (tick "Add python.exe to PATH"), then run INSTALL.bat again.
pause
exit /b 1

:download_failed
echo   [!] The download failed. Check your Internet connection, or install Python %PY_TAG%
echo       yourself from https://www.python.org/downloads/ (tick "Add python.exe to PATH"),
echo       then run INSTALL.bat again.
pause
exit /b 1

:bad_signature
echo   [!] The downloaded file does not carry a valid Python Software Foundation signature.
echo       It was NOT run. File: %PYINST%
echo       Delete it, then try again, or install Python yourself from https://www.python.org/downloads/
pause
exit /b 1

:install_failed
echo   [!] Python %PY_VERSION% does not seem to be installed (cancelled?).
echo       Run INSTALL.bat again, or install Python yourself from https://www.python.org/downloads/
pause
exit /b 1
