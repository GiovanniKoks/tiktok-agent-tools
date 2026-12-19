@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11+ nie jest zainstalowany. Zainstaluj Python i zaznacz Add Python to PATH.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Tworzenie srodowiska ZENTRYX...
  py -3.11 -m venv .venv
  if errorlevel 1 goto :error
)
echo Instalowanie zaleznosci...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error
ffmpeg -version >nul 2>nul
if errorlevel 1 (
  echo FFmpeg nie zostal znaleziony. Zainstaluj FFmpeg i dodaj folder bin do PATH.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\zentryx_gui.py
if errorlevel 1 goto :error
exit /b 0
:error
echo Blad instalacji lub uruchomienia ZENTRYX.
pause
exit /b 1
