@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher not found. Install Python 3.12 or newer from python.org.
  pause
  exit /b 1
)
py -3 -c "import sys; assert sys.version_info >= (3,12)" || goto fail
if not exist .venv\Scripts\python.exe py -3 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install pytest==9.0.2 || goto fail
where git >nul 2>nul || echo Git not found. Website can start but full diagnostics require Git for Windows.
echo Open http://127.0.0.1:8765 in your browser.
.venv\Scripts\python.exe -m forge.dashboard
pause
exit /b 0
:fail
echo Setup failed. Read the error above and try again.
pause
exit /b 1
