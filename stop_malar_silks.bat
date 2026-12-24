@echo off
setlocal EnableExtensions
title Malar Silks - Stop Servers

echo Stopping Malar Silks Backend (port 8000) and Frontend (port 3000)...

for %%P in (8000 3000) do (
    for /f "tokens=5" %%A in ('netstat -ano ^| findstr ":%%P " ^| findstr "LISTENING"') do (
        echo   Stopping PID %%A on port %%P...
        taskkill /PID %%A /F >nul 2>&1
    )
)

echo Done! Both servers stopped (SQL Server was NOT touched).
timeout /t 3 >nul
exit /b 0
