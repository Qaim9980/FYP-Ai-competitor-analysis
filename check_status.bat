@echo off
echo Checking backend status...
echo.

curl -s http://localhost:8000/health >nul 2>&1
if errorlevel 1 (
    echo [X] Backend is NOT running
    echo.
    echo To start backend:
    echo   cd "D:\Final FYP v2\competitive_intelligence_production"
    echo   python -m uvicorn api_server:app --host 0.0.0.0 --port 8000 --reload
    echo.
) else (
    echo [OK] Backend is running
    echo.
    curl -s http://localhost:8000/health
    echo.
)

echo.
echo Checking frontend...
curl -s http://localhost:5173 >nul 2>&1
if errorlevel 1 (
    echo [X] Frontend is NOT running
    echo.
    echo To start frontend:
    echo   cd "D:\Final FYP v2\competitive_intelligence_production\frontend-new"
    echo   npm run dev
    echo.
) else (
    echo [OK] Frontend is running at http://localhost:5173
)

pause
