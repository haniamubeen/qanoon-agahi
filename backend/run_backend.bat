@echo off
title Qanoon Agahi - Backend
echo =========================================
echo Starting Qanoon Agahi Backend Server...
echo =========================================

:: Change to the directory where this batch file is located
cd /d "%~dp0"

:: Check if virtual environment exists
if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment not found in %~dp0venv
    echo Please make sure the backend is properly setup.
    pause
    exit /b
)

:: Activate virtual environment
call venv\Scripts\activate.bat

:: Start the FastAPI server
echo Starting Uvicorn...
uvicorn api.server:app --reload --host 0.0.0.0 --port 8000

:: Pause if the server stops or crashes
pause
