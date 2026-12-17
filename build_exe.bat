@echo off
chcp 65001 > nul
setlocal
cd /d "%~dp0"
title WoWs Dashboard v2 - Build Windows EXE

echo ========================================================
echo  Build WoWsDashboardV2.exe for Windows
echo ========================================================
echo.
echo This is for the person building the release.
echo People who receive the finished ZIP do not need Python.
echo.

if exist "frontend\dist\index.html" goto :check_python_cmd
echo [ERROR] frontend\dist\index.html was not found.
echo The prebuilt frontend must be present. Re-extract the ZIP
echo (frontend\dist is included) and run this file again.
pause
exit /b 1

:check_python_cmd
set "PYTHON_CMD="
where py >nul 2>&1
if %errorlevel%==0 (
    set "PYTHON_CMD=py -3"
    goto :check_python
)

where python >nul 2>&1
if %errorlevel%==0 (
    set "PYTHON_CMD=python"
    goto :check_python
)

echo [ERROR] Python 3 was not found on this build PC.
echo Install Python 3.11 or 3.12, then run this file again.
pause
exit /b 1

:check_python
%PYTHON_CMD% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10 or later is required. Recommended: 3.11 or 3.12.
    pause
    exit /b 1
)

if exist ".venv-build\Scripts\python.exe" goto :install_deps
echo [1/4] Creating build environment .venv-build ...
%PYTHON_CMD% -m venv .venv-build
if %errorlevel% neq 0 (
    echo [ERROR] Failed to create the build environment.
    pause
    exit /b 1
)

:install_deps
echo [2/4] Installing runtime and build packages...
".venv-build\Scripts\python.exe" -m pip install --upgrade pip
if %errorlevel% neq 0 goto :build_error
".venv-build\Scripts\python.exe" -m pip install -r requirements-v2.txt -r requirements-build.txt
if %errorlevel% neq 0 goto :build_error

echo [3/4] Building the onedir executable with PyInstaller...
".venv-build\Scripts\python.exe" prune_frontend.py
".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean WoWsDashboardV2.spec
if %errorlevel% neq 0 goto :build_error

if not exist "dist\WoWsDashboardV2\WoWsDashboardV2.exe" goto :build_error

copy /y README_v2.md "dist\WoWsDashboardV2\README_v2.md" >nul
copy /y CHANGELOG.md "dist\WoWsDashboardV2\CHANGELOG.md" >nul

echo [4/4] Creating WoWsDashboardV2-windows.zip ...
if exist "WoWsDashboardV2-windows.zip" del /q "WoWsDashboardV2-windows.zip"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'dist\WoWsDashboardV2' -DestinationPath 'WoWsDashboardV2-windows.zip' -Force"
if %errorlevel% neq 0 goto :build_error

echo.
echo Build complete.
echo.
echo   Executable: dist\WoWsDashboardV2\WoWsDashboardV2.exe
echo   Share ZIP : WoWsDashboardV2-windows.zip
echo.
echo Share the whole ZIP. The exe needs the _internal folder beside it.
echo User data is stored in %%LOCALAPPDATA%%\WoWsDashboard, not in the ZIP.
echo.
pause
exit /b 0

:build_error
echo.
echo [ERROR] Build failed. Check the messages above.
pause
exit /b 1
