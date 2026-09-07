@echo off
setlocal EnableExtensions EnableDelayedExpansion
title OrchestraFlow AI - Starting Up
cd /d "%~dp0"

echo ========================================================
echo  OrchestraFlow AI - Starting Up
echo  Multi-Agent Project Planning ^& Coordination Platform
echo  Was made by Oleh Datsyk
echo ========================================================
echo.

REM ---- 1. Verify project files ----
if not exist "app.py" (
    echo [ERROR] app.py was not found in this folder.
    echo Make sure this script is inside the OrchestraFlow AI project folder.
    pause
    exit /b 1
)
if not exist "requirements.txt" (
    echo [ERROR] requirements.txt was not found in this folder.
    pause
    exit /b 1
)

REM ---- 2. Detect Python ----
set PYTHON_CMD=
for %%P in (python py) do (
    where %%P >nul 2>nul
    if not errorlevel 1 (
        if "!PYTHON_CMD!"=="" set PYTHON_CMD=%%P
    )
)
if "%PYTHON_CMD%"=="" (
    echo [ERROR] Python was not found on this system.
    echo Please install Python 3.11 or newer from https://www.python.org/downloads/
    echo During installation, check "Add Python to PATH".
    pause
    exit /b 1
)

echo Using Python command: %PYTHON_CMD%
%PYTHON_CMD% --version

REM ---- 3. Check Python version is 3.11+ ----
for /f "tokens=2 delims= " %%v in ('%PYTHON_CMD% --version 2^>^&1') do set PYVER=%%v
for /f "tokens=1,2 delims=." %%a in ("%PYVER%") do (
    set PYMAJOR=%%a
    set PYMINOR=%%b
)
if %PYMAJOR% LSS 3 (
    echo [ERROR] Python 3.11+ is required. Found %PYVER%.
    pause
    exit /b 1
)
if %PYMAJOR% EQU 3 if %PYMINOR% LSS 11 (
    echo [WARNING] Python %PYVER% detected. OrchestraFlow AI recommends Python 3.11+.
    echo Continuing anyway - if installation fails, please upgrade Python.
)

REM ---- 4. Create / repair virtual environment ----
set NEED_VENV=0
if not exist ".venv\Scripts\python.exe" set NEED_VENV=1

if %NEED_VENV% EQU 1 (
    echo.
    echo Creating virtual environment...
    if exist ".venv" rmdir /s /q ".venv"
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create the virtual environment.
        pause
        exit /b 1
    )
)

call ".venv\Scripts\activate.bat"
if errorlevel 1 (
    echo [ERROR] Failed to activate the virtual environment.
    pause
    exit /b 1
)

REM ---- 5. Upgrade pip and install dependencies ----
echo.
echo Upgrading pip...
python -m pip install --upgrade pip >nul

echo Installing dependencies from requirements.txt (this can take a few minutes on first run)...
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed. See the messages above.
    pause
    exit /b 1
)

REM ---- 6. Create .env from .env.example if missing ----
if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo.
        echo Created a new .env file from .env.example.
    )
)

echo.
echo ===========================================================
echo  AI PROVIDER SETUP ^(optional but recommended^)
echo ===========================================================
echo OrchestraFlow AI works without any AI keys - all project
echo management features ^(projects, tasks, milestones, risks,
echo reports^) function normally.
echo.
echo To unlock the multi-agent AI workflow, open the ".env" file
echo in this folder with any text editor and add one or more of:
echo    OPENAI_API_KEY=sk-...
echo    ANTHROPIC_API_KEY=sk-ant-...
echo    GEMINI_API_KEY=AIza...
echo Then restart this script.
echo ===========================================================
echo.

REM ---- 7. Launch the server in a separate window ----
echo Starting the OrchestraFlow AI server...
start "OrchestraFlow AI Server" cmd /k ".venv\Scripts\activate.bat && uvicorn app:app --host 127.0.0.1 --port 8000 --reload"

REM ---- 8. Poll the health endpoint, then open the browser ----
echo Waiting for the server to become ready...
set READY=0
for /l %%i in (1,1,30) do (
    if !READY! EQU 0 (
        curl -s -o nul -w "%%{http_code}" http://127.0.0.1:8000/api/health > "%TEMP%\of_health.txt" 2>nul
        set /p HTTP_CODE=<"%TEMP%\of_health.txt"
        if "!HTTP_CODE!"=="200" (
            set READY=1
        ) else (
            timeout /t 1 /nobreak >nul
        )
    )
)

if %READY% EQU 1 (
    echo Server is ready. Opening OrchestraFlow AI in your browser...
    set CHROME_PATH="C:\Program Files\Google\Chrome\Application\chrome.exe"
    if exist %CHROME_PATH% (
        start "" %CHROME_PATH% "http://localhost:8000"
    ) else (
        start "" "http://localhost:8000"
    )
) else (
    echo [WARNING] The server did not respond within 30 seconds.
    echo Check the "OrchestraFlow AI Server" window for errors, then open:
    echo    http://localhost:8000
    echo manually in your browser once it is ready.
)

echo.
echo This window can stay open or be closed - the server runs in its
echo own window ^("OrchestraFlow AI Server"^). Close that window to stop it.
pause
