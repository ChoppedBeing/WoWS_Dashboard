@echo off
chcp 65001 > nul
setlocal
cd /d "%~dp0"
title WoWs Dashboard v2 - Tests

rem 開発者向け: Pythonテスト + フロント型チェックを一括実行する。
rem 配布先では不要（exe利用にPython/Nodeは要らない）。

if exist ".venv-v2\Scripts\python.exe" goto :run_py
echo [1/3] Creating .venv-v2 and installing dev dependencies...
where py >nul 2>&1
if %errorlevel%==0 (py -3 -m venv .venv-v2) else (python -m venv .venv-v2)
if %errorlevel% neq 0 goto :error
".venv-v2\Scripts\python.exe" -m pip install -r requirements-dev.txt
if %errorlevel% neq 0 goto :error

:run_py
echo [2/3] Running Python tests...
".venv-v2\Scripts\python.exe" -m pytest
if %errorlevel% neq 0 goto :error

echo [3/3] Running frontend type check (npm ci + svelte-check)...
pushd frontend
call npm ci
if %errorlevel% neq 0 (popd & goto :error)
call npm run check
if %errorlevel% neq 0 (popd & goto :error)
popd

echo.
echo All tests passed.
pause
exit /b 0

:error
echo.
echo [ERROR] Tests failed. See messages above.
pause
exit /b 1
