@echo off
rem Double-click to open QA Test Runner (desktop GUI). Sets up the environment on first run.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo First run: setting up the environment, this takes a few minutes...
    py -m venv .venv || goto :error
    .venv\Scripts\python -m pip install -q -r requirements.txt -r requirements-gui.txt || goto :error
    .venv\Scripts\python -m playwright install chromium || goto :error
)

.venv\Scripts\python -c "import PySide6, psutil" 2>nul || (
    echo Installing GUI dependencies...
    .venv\Scripts\python -m pip install -q -r requirements-gui.txt || goto :error
)

start "" .venv\Scripts\pythonw.exe -m qa_runner
exit /b 0

:error
echo.
echo Setup failed. Check that Python 3.12 is installed (py command).
pause
exit /b 1
