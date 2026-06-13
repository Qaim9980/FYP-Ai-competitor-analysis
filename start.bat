@echo off
echo ========================================
echo   IntelEdge AI - Starting Application
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.8+
    pause
    exit /b 1
)

REM Check Node
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js not found. Please install Node.js 16+
    pause
    exit /b 1
)

echo [1/4] Installing Python dependencies...
pip install -q -r requirements-api.txt
if errorlevel 1 (
    echo [ERROR] Failed to install Python dependencies
    pause
    exit /b 1
)

echo [2/4] Initializing database...
python init_users_db.py

echo [3/4] Starting backend server...
start "Backend Server" cmd /k "python -m uvicorn api_server:app --reload --host 0.0.0.0 --port 8000"
timeout /t 3 /nobreak >nul

echo [4/4] Starting frontend...
cd frontend-new
if not exist node_modules (
    echo Installing frontend dependencies...
    call npm install
)
start "Frontend Server" cmd /k "npm run dev"
cd ..

echo.
echo ========================================
echo   Application Started Successfully!
echo ========================================
echo.
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:5173
echo API Docs: http://localhost:8000/docs
echo.
echo Press Ctrl+C in each window to stop servers
echo.
pause
