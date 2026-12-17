@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

rem WoWs Dashboard v2 (minimal) launcher.
rem First run: creates .venv-v2 and installs requirements-v2.txt.
rem Later runs: skips install when .venv-v2\.deps-installed-v2 exists.
rem To reinstall dependencies, delete .venv-v2\.deps-installed-v2
rem (or delete the whole .venv-v2 folder) and run this again.

set "VENV_PY=.venv-v2\Scripts\python.exe"
set "MARKER=.venv-v2\.deps-installed-v2"

if exist "%VENV_PY%" goto :check_deps

echo Creating virtual environment (.venv-v2)...
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -m venv .venv-v2
) else (
    python -m venv .venv-v2
)
if not exist "%VENV_PY%" (
    echo [ERROR] Failed to create .venv-v2.
    echo Please install Python 3.10 or later from https://www.python.org/
    echo and make sure "py" or "python" is available in PATH.
    pause
    exit /b 1
)

:check_deps
if exist "%MARKER%" goto :run

echo Installing dependencies (first run only, may take a minute)...
"%VENV_PY%" -m pip install --disable-pip-version-check -r requirements-v2.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies.
    echo Check your internet connection and run run_v2.bat again.
    pause
    exit /b 1
)
echo installed> "%MARKER%"

:run
"%VENV_PY%" launcher_v2.py
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Launcher failed. See the message above.
    pause
    exit /b 1
)

endlocal
