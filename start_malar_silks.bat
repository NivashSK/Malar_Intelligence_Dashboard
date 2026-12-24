@echo off
setlocal EnableExtensions
title Malar Silks - Launcher

set "ROOT=%~dp0"
set "VENV_PY=%ROOT%.venv\Scripts\python.exe"
set "BACKEND_DIR=%ROOT%backend"
set "FRONTEND_DIR=%ROOT%frontend"

echo ========================================================
echo   MALAR SILKS - RETAIL MANAGEMENT ^& INTELLIGENCE SYSTEM
echo ========================================================
echo.

REM 1. Verify Python venv
if not exist "%VENV_PY%" (
    echo [ERROR] Python virtual environment not found at:
    echo         "%VENV_PY%"
    echo Run setup first.
    pause
    exit /b 1
)

REM 2. Check SQL Server Express service status
sc query "MSSQL$SQLEXPRESS" | find "RUNNING" >nul 2>&1
if errorlevel 1 (
    echo [WARN] MSSQL$SQLEXPRESS service does not appear to be running.
    echo        Start it from Services if database connection fails.
    echo.
)

REM 3. Ensure Next.js production build exists
if not exist "%FRONTEND_DIR%\.next\BUILD_ID" (
    echo [INFO] Frontend production build not found. Building now...
    call npm --prefix "%FRONTEND_DIR%" run build
    if errorlevel 1 (
        echo [ERROR] Frontend build failed.
        pause
        exit /b 1
    )
)

REM 4. Start Backend (FastAPI on port 8000) if not already listening
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if errorlevel 1 (
    echo [1/2] Starting FastAPI Backend on http://127.0.0.1:8000 ...
    start "Malar Silks - Backend (8000)" /D "%BACKEND_DIR%" cmd /k ""%VENV_PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
) else (
    echo [1/2] Backend is already running on port 8000.
)

REM Wait briefly for backend health endpoint
echo       Waiting for backend to become ready...
set /a TRIES=0
:wait_backend
set /a TRIES+=1
curl -sf http://127.0.0.1:8000/api/health >nul 2>&1
if not errorlevel 1 goto backend_ready
if %TRIES% GEQ 20 (
    echo [WARN] Backend health check timed out after 20s. Check the Backend window for errors.
    goto start_frontend
)
timeout /t 1 /nobreak >nul
goto wait_backend

:backend_ready
echo       Backend is ONLINE!

:start_frontend
REM 5. Start Frontend (Next.js on port 3000) if not already listening
netstat -ano | findstr ":3000 " | findstr "LISTENING" >nul 2>&1
if errorlevel 1 (
    echo [2/2] Starting Next.js Frontend on http://127.0.0.1:3000 ...
    start "Malar Silks - Frontend (3000)" /D "%FRONTEND_DIR%" cmd /k "npm run start -- -H 127.0.0.1 -p 3000"
) else (
    echo [2/2] Frontend is already running on port 3000.
)

timeout /t 3 /nobreak >nul

echo.
echo ========================================================
echo   Malar Silks Portal is starting up:
echo   - Web App : http://127.0.0.1:3000
echo   - API     : http://127.0.0.1:8000/api/health
echo.
echo   Keep the two server windows open while using the app.
echo   To stop both servers, run stop_malar_silks.bat
echo ========================================================
echo.

start "" http://127.0.0.1:3000
timeout /t 4 >nul
exit /b 0
