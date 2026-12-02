@echo off
REM ============================================
REM   AGI - Run (Windows)
REM   Double-click to start the server and open the screen.
REM   First time? Run the install bat file first.
REM ============================================
cd /d "%~dp0"

echo ============================================
echo   AGI - Run (Windows)
echo ============================================
echo.

REM --- 1) Python check ---
python --version >nul 2>&1
if errorlevel 1 (
  echo [!] Python not found.
  echo     Run the install bat file in this folder first.
  pause & exit /b
)

REM --- 2) Package check ---
python -c "import PIL, numpy, playwright" >nul 2>&1
if errorlevel 1 (
  echo [!] Required packages are missing.
  echo     Run the install bat file in this folder first.
  pause & exit /b
)

REM --- 3) Browser path (same as the install bat file) ---
set "PLAYWRIGHT_BROWSERS_PATH=%~dp0programs\browsers"

REM --- 4) Open the screen when the server is ready ---
echo Starting... first start can take 1-2 min (loading dictionaries).
echo The screen will open automatically: http://localhost:8000
echo To stop: close this window or press Ctrl + C.
echo.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 300;$i++){try{Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 http://127.0.0.1:8000/stats | Out-Null; Start-Process 'http://localhost:8000'; break}catch{Start-Sleep -Seconds 2}}"

REM --- 5) Run server (this window stays open while it runs) ---
python server.py

echo.
echo Server stopped.
pause
