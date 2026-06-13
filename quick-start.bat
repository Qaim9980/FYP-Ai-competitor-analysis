@echo off
REM Quick start - assumes dependencies already installed

echo Starting Backend...
start "Backend" cmd /k "python -m uvicorn api_server:app --reload --port 8000"

timeout /t 2 /nobreak >nul

echo Starting Frontend...
cd frontend-new
start "Frontend" cmd /k "npm run dev"
cd ..

echo.
echo Servers starting...
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:5173
echo.
