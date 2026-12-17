@echo off
chcp 65001 > nul
setlocal
cd /d "%~dp0"
title WoWs Dashboard v2 - Fast Build (check only)

echo ========================================================
echo  Fast build WoWsDashboardV2.exe (for checking changes)
echo ========================================================
echo.
echo Skips pip install and ZIP creation to save time.
echo For a shareable release, run build_exe.bat instead.
echo.

if exist ".venv-build\Scripts\python.exe" goto :build
echo [ERROR] Build environment .venv-build was not found.
echo Run build_exe.bat once first to create it, then use this file.
pause
exit /b 1

:build
echo [1/2] Building the onedir executable with PyInstaller (cache enabled)...
".venv-build\Scripts\python.exe" prune_frontend.py
".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm WoWsDashboardV2.spec
if %errorlevel% neq 0 goto :build_error

if not exist "dist\WoWsDashboardV2\WoWsDashboardV2.exe" goto :build_error

echo [2/2] Copying documents...
copy /y README_v2.md "dist\WoWsDashboardV2\README_v2.md" >nul

echo.
echo Fast build complete. This is a check-only build.
echo.
echo   Executable: dist\WoWsDashboardV2\WoWsDashboardV2.exe
echo.
echo No ZIP was created. For distribution, run build_exe.bat.
echo User data is stored in %%LOCALAPPDATA%%\WoWsDashboard.
echo.
pause
exit /b 0

:build_error
echo.
echo [ERROR] Build failed. Check the messages above.
pause
exit /b 1
