@echo off
setlocal enabledelayedexpansion

echo ============================================================
echo   KaryaTrace - Track Every Material. Control Every Process.
echo ============================================================
echo.

REM Check if ports 8271 or 5271 are already in use
netstat -ano | findstr ":8271 " | findstr "LISTENING" >nul
if %errorlevel%==0 (
    echo [ERROR] Port 8271 is already occupied. Please free port 8271 before starting KaryaTrace.
    exit /b 1
)

netstat -ano | findstr ":5271 " | findstr "LISTENING" >nul
if %errorlevel%==0 (
    echo [ERROR] Port 5271 is already occupied. Please free port 5271 before starting KaryaTrace.
    exit /b 1
)

if not exist "backend\.venv\Scripts\python.exe" (
    echo [INFO] Creating Python virtual environment...
    python -m venv backend\.venv
    backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
)

if not exist "backend\.env" (
    echo [INFO] Creating backend\.env from backend\.env.example...
    copy backend\.env.example backend\.env >nul
)

if not exist "frontend\node_modules" (
    echo [INFO] Installing frontend dependencies...
    pushd frontend
    call npm install
    popd
)

echo [INFO] Starting KaryaTrace Backend on http://127.0.0.1:8271 ...
start "KaryaTrace Backend (8271)" cmd /k "cd /d "%~dp0backend" && .venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8271"

echo [INFO] Starting KaryaTrace Frontend on http://127.0.0.1:5271 ...
start "KaryaTrace Frontend (5271)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo KaryaTrace is starting:
echo   Frontend: http://127.0.0.1:5271
echo   Backend:  http://127.0.0.1:8271
echo   API Docs: http://127.0.0.1:8271/docs
echo.
endlocal
