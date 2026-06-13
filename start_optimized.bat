@echo off
REM Competitive Intelligence Platform - Optimized Startup Script (Windows)

echo ========================================
echo Starting Competitive Intelligence Platform (Optimized)
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed. Please install Python 3.8 or higher.
    pause
    exit /b 1
)

REM Check if Node.js is installed
node --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js is not installed. Please install Node.js 16 or higher.
    pause
    exit /b 1
)

REM Install Python dependencies
echo Installing Python dependencies...
pip install -r requirements-api.txt

REM Initialize databases
echo Initializing databases...
python init_users_db.py

REM Start backend
echo.
echo Starting optimized backend server...
echo    - Caching: Enabled
echo    - Compression: Enabled
echo    - Async: Enabled
echo    - Note: Multi-worker mode not available on Windows
echo.

REM Start backend with error logging
echo Starting backend server...
start "Backend Server" cmd /k "uvicorn api_server:app --host 0.0.0.0 --port 8000 || pause"

REM Wait for backend to start
echo Waiting for backend to initialize...
timeout /t 8 /nobreak >nul

REM Check if backend is running
echo Checking backend health...
curl -s http://localhost:8000/health >nul 2>&1
if errorlevel 1 (
    echo.
    echo WARNING: Backend may not be running properly
    echo Check the Backend Server window for errors
    echo.
    echo Common issues:
    echo   1. Port 8000 already in use
    echo   2. Missing dependencies - run: pip install -r requirements-api.txt
    echo   3. Python path issues
    echo.
    echo Press any key to continue anyway or Ctrl+C to exit...
    pause >nul
)

echo Backend is healthy
echo.

REM Start frontend
echo Starting frontend...
cd frontend-new

REM Install frontend dependencies if needed
if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install
)

echo Starting frontend dev server...
start "Frontend Server" cmd /k "npm run dev"

echo.
echo ========================================
echo Platform is running!
echo ========================================
echo.
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:5173
echo API Docs: http://localhost:8000/docs
echo.
echo Performance Features:
echo   - Response caching (30s TTL)
echo   - GZip compression
echo   - Async processing
echo   - Request retry and timeout
echo   - Connection pooling
echo.
echo Close the command windows to stop the services
echo.
pause
