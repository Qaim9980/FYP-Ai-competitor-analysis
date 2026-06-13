@echo off
echo Stopping servers...

REM Kill Python processes (backend)
taskkill /F /IM python.exe /FI "WINDOWTITLE eq Backend*" 2>nul
taskkill /F /FI "WINDOWTITLE eq Backend Server*" 2>nul

REM Kill Node processes (frontend)
taskkill /F /IM node.exe /FI "WINDOWTITLE eq Frontend*" 2>nul

echo Servers stopped.
pause
