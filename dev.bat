@echo off
title Wallstreet Dashboard - Development Environment
color 0A

echo.
echo ============================================
echo   Wallstreet Dashboard - Dev Environment
echo ============================================
echo.

:: Kill any existing Python processes on our ports
echo [1/4] Stopping any existing servers...
taskkill /F /IM python.exe 2>nul
timeout /t 2 /nobreak >nul

:: Start backend with hot-reload (need to be in backend dir for imports)
echo [2/4] Starting Backend (port 8001) with hot-reload...
start "Backend Server" cmd /k "cd /d %~dp0backend && ..\venv\Scripts\activate && uvicorn main:app --reload --host 0.0.0.0 --port 8001"

:: Wait for backend to initialize
timeout /t 4 /nobreak >nul

:: Start frontend
echo [3/4] Starting Frontend (port 3000)...
start "Frontend Server" cmd /k "cd /d %~dp0 && call venv\Scripts\activate && python -m http.server 3000 --directory frontend"

:: Wait for frontend to initialize
timeout /t 2 /nobreak >nul

:: Open browser
echo [4/4] Opening browser...
start http://localhost:3000

echo.
echo ============================================
echo   Development servers are running!
echo ============================================
echo.
echo   Frontend: http://localhost:3000
echo   Backend:  http://localhost:8001 (hot-reload enabled)
echo.
echo   TIP: Backend auto-reloads on .py file changes
echo   NOTE: For frontend changes, just refresh browser (F5)
echo         The JS auto-versioning prevents cache issues
echo.
echo   Press any key to stop all servers...
pause >nul

:: Cleanup
echo.
echo Stopping servers...
taskkill /F /IM python.exe 2>nul
echo Done!
