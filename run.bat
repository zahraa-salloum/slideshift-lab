@echo off
rem Starts SlideShift Lab on this computer only, then opens it in the browser.
cd /d "%~dp0"
if not exist .venv (
  echo First run: creating the Python environment. This takes a few minutes.
  python -m venv .venv || goto :error
  .venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt || goto :error
)
if not exist .env copy .env.example .env >nul
start "" http://127.0.0.1:8765
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
goto :eof
:error
echo Setup failed. Check that Python 3.11 or newer is installed.
pause
