@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11+ nie jest zainstalowany. Zainstaluj Python i zaznacz Add Python to PATH.
  pause
  exit /b 1
)
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if errorlevel 1 (
  echo Wymagany jest Python 3.11 lub nowszy.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Tworzenie srodowiska ZENTRYX...
  py -3 -m venv .venv
  if errorlevel 1 goto :error
)
echo Instalowanie zaleznosci podstawowych...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error
echo Instalowanie interfejsu PySide6...
".venv\Scripts\python.exe" -m pip install -r requirements-ui.txt
if errorlevel 1 goto :error
ffmpeg -version >nul 2>nul
if errorlevel 1 (
  echo FFmpeg nie zostal znaleziony. Zainstaluj FFmpeg i dodaj folder bin do PATH.
  pause
  exit /b 1
)
choice /c YN /n /m "Czy zainstalowac opcjonalne sledzenie twarzy YuNet? [Y/N] "
if errorlevel 2 goto :launch
echo Instalowanie OpenCV do sledzenia twarzy...
".venv\Scripts\python.exe" -m pip install -r requirements-face.txt
if errorlevel 1 goto :error
echo Pobieranie i weryfikacja modelu YuNet...
".venv\Scripts\python.exe" scripts\download_face_model.py
if errorlevel 1 goto :error
:launch
".venv\Scripts\python.exe" scripts\zentryx_qt_gui.py
if errorlevel 1 goto :error
exit /b 0
:error
echo Blad instalacji lub uruchomienia ZENTRYX.
pause
exit /b 1
