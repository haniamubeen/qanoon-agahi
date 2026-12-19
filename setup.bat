@echo off
title Qanoon Agahi - First Time Setup
echo ========================================================
echo        Qanoon Agahi - Initial Project Setup
echo ========================================================
echo.

:: Ensure running from project root
cd /d "%~dp0"

:: ----------------------------------------------------------
:: 1. BACKEND SETUP
:: ----------------------------------------------------------
echo [1/2] Setting up Backend environment...
echo --------------------------------------------------------

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH!
    echo Please install Python 3.10+ and ensure "Add Python to PATH" is checked.
    pause
    exit /b 1
)

cd /d "%~dp0backend"

if not exist "venv\Scripts\activate.bat" (
    echo Creating Python virtual environment ^(venv^)...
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

echo Installing backend dependencies from requirements.txt...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [WARNING] Some dependencies failed to install. Please check errors above.
)

echo Checking and downloading missing local + Ollama models...
python download_model.py
if %errorlevel% neq 0 (
    echo [WARNING] One or more models could not be downloaded automatically.
    echo           You can re-run later: cd backend ^&^& venv\Scripts\activate ^&^& python download_model.py
)

echo Checking vector database (ChromaDB)...
if not exist "db\chroma_store\chroma.sqlite3" (
    echo Vector database not found. Ingesting Pakistani legal corpus...
    python -m ingestion.ingest
    if %errorlevel% neq 0 (
        echo [WARNING] Ingestion failed. Re-run later with: python -m ingestion.ingest
    )
) else (
    echo Vector database already exists. Skipping ingestion.
)

echo Initializing database tables and default admin account...
python seed.py

:: ----------------------------------------------------------
:: 2. FRONTEND SETUP
:: ----------------------------------------------------------
echo.
echo [2/2] Setting up Frontend dependencies...
echo --------------------------------------------------------

cd /d "%~dp0frontend"

where npm >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Node.js / npm is not installed or not in PATH!
    echo Please install Node.js ^(LTS version^) from https://nodejs.org/
    pause
    exit /b 1
)

echo Installing npm packages...
call npm install
if %errorlevel% neq 0 (
    echo [ERROR] npm install encountered an error.
    pause
    exit /b 1
)

:: ----------------------------------------------------------
:: SETUP COMPLETE
:: ----------------------------------------------------------
echo.
echo ========================================================
echo          Setup Completed Successfully!
echo ========================================================
echo.
echo To run the project:
echo   1. Start Backend:  Double-click backend\run_backend.bat
echo   2. Start Frontend: Double-click frontend\run_frontend.bat
echo.
echo Default Admin credentials:
echo   Email:    admin@qanoonagahi.pk
echo   Password: admin123
echo ========================================================
echo.
pause
