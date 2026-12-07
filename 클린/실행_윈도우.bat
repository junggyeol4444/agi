@echo off
REM ============================================
REM   AGI - Run (Windows)
REM   Double-click to start the server and open the screen.
REM   Uses the Python and packages already on this PC (no version is fixed).
REM ============================================
cd /d "%~dp0"

echo ============================================
echo   AGI - Run (Windows)
echo ============================================
echo.

REM --- 1) Python on this PC (any version) ---
call :FINDPY
if defined PY goto PYOK
echo [!] No Python on this PC.
echo     Run the install bat file in this folder first.
pause
exit /b
:PYOK
echo Python on this PC:
%PY% --version

REM --- 2) Packages: only missing ones are installed (the version pip picks for this Python).
REM     If one cannot be installed, the baby still runs without that part.
call :NEED PIL Pillow
call :NEED numpy numpy
call :NEED playwright playwright
call :NEED pytesseract pytesseract

REM --- 3) Browser: Chrome or Edge on this PC is used. Only if the install bat had to get
REM     the playwright browser (no Chrome/Edge), tell playwright where it is.
if exist "%~dp0programs\browsers" set "PLAYWRIGHT_BROWSERS_PATH=%~dp0programs\browsers"

REM --- 4) Open the screen when the server is ready ---
echo.
echo Starting... first start can take 1-2 min (getting the dictionary).
echo The screen will open automatically: http://localhost:8000
echo To stop: close this window or press Ctrl + C.
echo.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for($i=0;$i -lt 300;$i++){try{Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 http://127.0.0.1:8000/stats | Out-Null; Start-Process 'http://localhost:8000'; break}catch{Start-Sleep -Seconds 2}}"

REM --- 5) Run server (this window stays open while it runs) ---
%PY% server.py

echo.
echo Server stopped.
pause
exit /b

:FINDPY
set "PY="
python --version >nul 2>&1
if not errorlevel 1 set "PY=python"
if defined PY exit /b
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3"
exit /b

:NEED
%PY% -c "import %~1" >nul 2>&1
if not errorlevel 1 exit /b
echo %~2: not on this PC - installing
%PY% -m pip install %~2
if errorlevel 1 echo [!] %~2 could not be installed - the baby runs without it
exit /b
