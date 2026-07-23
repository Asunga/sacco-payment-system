@echo off
REM SACCO Payment System - Startup Script for Windows

echo.
echo ========================================
echo   SACCO Payment System Startup
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher from https://www.python.org
    pause
    exit /b 1
)

echo [1/4] Checking Python version...
python --version
echo.

REM Check if virtual environment exists
if not exist venv (
    echo [2/4] Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment
        pause
        exit /b 1
    )
) else (
    echo [2/4] Virtual environment already exists
)
echo.

REM Activate virtual environment
echo [3/4] Activating virtual environment...
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment
    pause
    exit /b 1
)
echo.

REM Install/update dependencies
echo [4/4] Installing dependencies...
pip install -q -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)
echo.

REM Start the application
echo ========================================
echo   Starting SACCO Payment System...
echo ========================================
echo.
echo Accessing the application:
echo   - URL: http://localhost:5000
echo   - Admin Email: admin@sacco.local
echo   - Admin Password: Admin123!
echo.
echo Press Ctrl+C to stop the server
echo.

python run.py

pause
