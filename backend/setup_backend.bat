@echo off
title Qanoon Agahi - Backend Setup
echo ========================================================
echo        Setting up Qanoon Agahi Backend
echo ========================================================
echo.

cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    echo Please install Python 3.10+ and ensure "Add Python to PATH" is checked.
    pause
    exit /b 1
)

if not exist "venv\Scripts\activate.bat" (
    echo [1/5] Creating Python virtual environment ^(venv^)...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [1/5] Virtual environment already exists.
)

echo Activating virtual environment...
call venv\Scripts\activate.bat

echo.
echo [2/5] Upgrading pip and installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [WARNING] Some dependencies failed to install. Check errors above.
)

echo.
echo [3/5] Checking and downloading missing local + Ollama models...
python download_model.py
if %errorlevel% neq 0 (
    echo [WARNING] One or more models could not be downloaded automatically.
    echo           You can re-run: python download_model.py
)

echo.
echo [4/5] Checking vector database (ChromaDB)...
if not exist "db\chroma_store\chroma.sqlite3" (
    echo Vector database not found. Ingesting Pakistani legal corpus...
    python -m ingestion.ingest
    if %errorlevel% neq 0 (
        echo [WARNING] Ingestion failed. Re-run later with: python -m ingestion.ingest
    )
) else (
    echo Vector database already exists. Skipping ingestion.
)

echo.
echo [5/5] Initializing database tables and admin user...
python seed.py

echo.
echo ========================================================
echo  Backend setup complete! Run run_backend.bat to start.
echo ========================================================
pause
