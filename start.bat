@echo off
echo Cerrando procesos anteriores...
taskkill /F /FI "WINDOWTITLE eq Wallstreet*" 2>nul

echo.
echo Iniciando Wallstreet Dashboard...
echo.

REM Start backend
start "Wallstreet Backend" cmd /k "cd /d %~dp0backend && ..\venv\Scripts\python.exe main.py"

REM Wait for backend
timeout /t 4 /nobreak > nul

REM Start frontend  
start "Wallstreet Frontend" cmd /k "cd /d %~dp0frontend && ..\venv\Scripts\python.exe -m http.server 3000"

REM Wait and open browser
timeout /t 2 /nobreak > nul
start http://localhost:3000

echo.
echo Dashboard iniciado!
echo Backend: http://localhost:8001
echo Frontend: http://localhost:3000
echo.
pause
