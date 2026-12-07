@echo off
cd /d "%~dp0"
echo ============================================
echo   AGI - Install (Windows)
echo   Uses what is already on this PC: Python, packages, Chrome or Edge.
echo   Only missing things are installed. No version is fixed.
echo ============================================
echo.

REM --- 1) Python: whatever version is on this PC ---
call :FINDPY
if defined PY goto PYOK
echo [1/3] No Python on this PC. Installing the newest Python that winget offers...
winget --version >nul 2>&1
if errorlevel 1 goto NOWINGET
set "PYID="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "$v = winget search --id Python.Python.3 --source winget --accept-source-agreements | Select-String -Pattern 'Python\.Python\.3\.(\d+)' -AllMatches | ForEach-Object { $_.Matches } | ForEach-Object { [int]$_.Groups[1].Value } | Sort-Object -Unique | Select-Object -Last 1; if ($v) { 'Python.Python.3.' + $v }"`) do set "PYID=%%i"
if not defined PYID goto NOWINGET
winget install -e --id %PYID% --accept-source-agreements --accept-package-agreements
echo.
echo [+] Python installed. Close this window and run this file again.
pause
exit /b

:NOWINGET
echo [!] Could not install Python automatically.
echo     Install any Python from https://www.python.org/downloads/
echo     (check "Add Python to PATH"), then run this file again.
pause
exit /b

:PYOK
echo [1/3] Python on this PC:
%PY% --version

REM --- 2) Packages: keep what is installed, add only what is missing (pip picks a version that fits this Python) ---
echo [2/3] Packages
%PY% -m pip --version >nul 2>&1
if errorlevel 1 %PY% -m ensurepip --upgrade >nul 2>&1
call :NEED PIL Pillow
call :NEED numpy numpy
call :NEED playwright playwright
call :NEED pytesseract pytesseract
call :NEED kollocate kollocate
call :NEED pyautogui pyautogui
call :NEED pyperclip pyperclip
call :NEED pynput pynput

REM --- 3) Browser: use Chrome or Edge on this PC ---
echo [3/3] Browser
call :FINDBROWSER
if defined BROWSER goto BROWSEROK
echo     No Chrome or Edge on this PC - getting the playwright browser once.
set "PLAYWRIGHT_BROWSERS_PATH=%~dp0programs\browsers"
%PY% -m playwright install chromium
goto TESS
:BROWSEROK
echo     %BROWSER% is on this PC - the baby uses it, nothing to download.

:TESS
call :FINDTESS
if defined TESS echo     Tesseract-OCR is on this PC - used for reading screen text.
if not defined TESS echo     (Optional) Tesseract-OCR for reading screen text: https://github.com/UB-Mannheim/tesseract/wiki

echo.
echo ============================================
echo   DONE!  Now run:  the run bat file in this folder
echo   (first start takes 1-2 min to get the dictionary)
echo ============================================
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
if not errorlevel 1 goto NEEDHAVE
echo     %~2: not on this PC - installing
%PY% -m pip install %~2
if errorlevel 1 echo     [!] %~2 could not be installed - the baby runs without it
exit /b
:NEEDHAVE
echo     %~2: already on this PC - kept as is
exit /b

:FINDBROWSER
set "BROWSER="
if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "BROWSER=Chrome"
if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "BROWSER=Chrome"
if exist "%LocalAppData%\Google\Chrome\Application\chrome.exe" set "BROWSER=Chrome"
if defined BROWSER exit /b
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=Edge"
if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=Edge"
exit /b

:FINDTESS
set "TESS="
where tesseract >nul 2>&1
if not errorlevel 1 set "TESS=1"
if exist "%ProgramFiles%\Tesseract-OCR\tesseract.exe" set "TESS=1"
if exist "%ProgramFiles(x86)%\Tesseract-OCR\tesseract.exe" set "TESS=1"
if exist "%LocalAppData%\Programs\Tesseract-OCR\tesseract.exe" set "TESS=1"
exit /b
