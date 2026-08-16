@echo off
title Qanoon Agahi - Backend Setup
echo ========================================================
echo        Setting up Qanoon Agahi Backend (One-time)
echo ========================================================
echo.

cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    pause
    exit /b 1
)

if not exist "venv\Scripts\activate.bat" (
    echo Creating Python virtual environment (venv)...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo Virtual environment already exists.
)

echo Activating virtual environment...
call venv\Scripts\activate.bat

echo Upgrading pip...
python -m pip install --upgrade pip

echo Installing dependencies from requirements.txt...
pip install -r requirements.txt

echo Initializing database tables and admin user...
python seed.py

echo.
echo ========================================================
echo  Backend setup complete! Run run_backend.bat to start.
echo ========================================================
pause
