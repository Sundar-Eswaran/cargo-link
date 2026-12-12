@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   CargoLink AI - Starting Backend and Frontend (Windows)
echo ============================================================

REM Start local PostgreSQL 18 if .pgdata exists and port 5433 is free;
REM otherwise backend automatically falls back to zero-setup SQLite.
if exist "%~dp0.pgdata\PG_VERSION" (
    if exist "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe" (
        echo [1/3] Starting local PostgreSQL 18 on port 5433...
        start "CargoLink-Postgres" /min "C:\Program Files\PostgreSQL\18\bin\postgres.exe" -D "%~dp0.pgdata" -p 5433 -h 127.0.0.1
        timeout /t 2 /nobreak >nul
    )
) else (
    echo [1/3] Using zero-setup SQLite fallback (cargolink.db).
)

echo [2/3] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "CargoLink-Backend" cmd /k "cd /d %~dp0backend && uvicorn app.main:app --host 127.0.0.1 --port 8000"

timeout /t 2 /nobreak >nul

echo [3/3] Starting Vite Frontend on http://127.0.0.1:5173 ...
start "CargoLink-Frontend" cmd /k "cd /d %~dp0frontend && npm run dev -- --host 127.0.0.1 --port 5173"

timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:5173"
echo CargoLink AI started. Close the server windows to stop.
