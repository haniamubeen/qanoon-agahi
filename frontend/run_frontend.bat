@echo off
title Qanoon Agahi - Frontend
echo =========================================
echo Starting Qanoon Agahi Frontend Server...
echo =========================================

:: Change to the directory where this batch file is located
cd /d "%~dp0"

:: Start the Vite dev server
echo Starting Vite...
npm run dev

:: Pause if the server stops or crashes
pause
