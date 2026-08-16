@echo off
title Qanoon Agahi - Frontend Setup
echo ========================================================
echo        Setting up Qanoon Agahi Frontend (One-time)
echo ========================================================
echo.

cd /d "%~dp0"

where npm >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Node.js / npm is not installed or not in PATH!
    pause
    exit /b 1
)

echo Installing frontend dependencies via npm...
call npm install

echo.
echo ========================================================
echo  Frontend setup complete! Run run_frontend.bat to start.
echo ========================================================
pause
