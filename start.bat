@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   GreenWatch - Community Tree Plantation & Survival Monitor
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment. Ensure Python 3 is installed and on PATH.
        pause
        exit /b 1
    )
)

echo [2/4] Activating virtual environment...
call ".venv\Scripts\activate.bat"

echo [3/4] Checking and installing dependencies...
".venv\Scripts\python.exe" -c "import flask, flask_sqlalchemy, qrcode, PIL, dotenv" 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install Python dependencies.
        pause
        exit /b 1
    )
)

echo [4/4] Initializing SQLite database if required...
".venv\Scripts\python.exe" -m flask --app app init-db

echo.
echo Server starting at: http://127.0.0.1:5000
echo Demo Admin:     admin@greenwatch.edu / Admin@123
echo Demo Volunteer: aarav@greenwatch.edu / Volunteer@123
echo Press CTRL+C to stop the server.
echo.

start "" "http://127.0.0.1:5000"
".venv\Scripts\python.exe" app.py
