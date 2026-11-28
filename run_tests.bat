@echo off
rem Double-click to run tests. The window stays open and the HTML report opens at the end.
cd /d "%~dp0"
title QA Automation Portfolio

if not exist ".venv\Scripts\python.exe" (
    echo First run: setting up the environment, this takes a minute...
    py -m venv .venv || goto :error
    .venv\Scripts\python -m pip install -q -r requirements.txt || goto :error
    .venv\Scripts\python -m playwright install chromium || goto :error
)

:menu
cls
echo ==========================================
echo    QA Automation Portfolio - test runner
echo ==========================================
echo.
echo   1. All tests (UI + API, parallel)
echo   2. Smoke (critical path, fastest)
echo   3. UI only
echo   4. UI with visible browser
echo   5. API only
echo   6. Open last report
echo   0. Exit
echo.
choice /c 1234560 /n /m "Choose: "
set opt=%errorlevel%

if %opt%==1 set args=-n auto
if %opt%==2 set args=-m smoke
if %opt%==3 set args=-m ui
if %opt%==4 set args=-m ui --headed
if %opt%==5 set args=-m api
if %opt%==6 goto :report
if %opt%==7 exit /b 0

echo.
.venv\Scripts\python -m pytest %args%
set rc=%errorlevel%
echo.
if %rc%==0 (
    color 2F
    echo ==========================================
    echo    ALL TESTS PASSED
    echo ==========================================
) else (
    color 4F
    echo ==========================================
    echo    SOME TESTS FAILED - see details above
    echo ==========================================
)

:report
if exist "reports\report.html" start "" "reports\report.html"
echo.
pause
color 07
goto :menu

:error
echo.
echo Setup failed. Check that Python is installed (py command).
pause
exit /b 1
