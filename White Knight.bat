@echo off
rem Starts White Knight. The first run sets up its own Python environment.
cd /d "%~dp0"
if not exist ".venv\ready" (
  echo Setting up White Knight. This happens only once.
  where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
  if errorlevel 1 goto nopython
  ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
  if errorlevel 1 goto failed
  echo ok> ".venv\ready"
)
start "" ".venv\Scripts\pythonw.exe" -m whiteknight
exit /b 0

:nopython
echo Python 3.11 or newer is needed. Get it from https://www.python.org/downloads/
pause
exit /b 1

:failed
echo The setup did not finish. Check your internet connection and start again.
pause
exit /b 1
