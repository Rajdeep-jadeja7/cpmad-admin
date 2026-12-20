@echo off
setlocal

title BakeBridge Admin Launcher
set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "FRONTEND_DIR=%ROOT_DIR%frontend"

echo ========================================================
echo   BakeBridge Admin Portal - Local Development Launcher
echo ========================================================
echo.

REM --- Pre-flight checks ---
if not exist "%BACKEND_DIR%\.venv\Scripts\uvicorn.exe" (
    echo [ERROR] Python virtual environment not found at:
    echo         %BACKEND_DIR%\.venv\Scripts\uvicorn.exe
    echo         Run setup in backend/ first: python -m venv .venv ^&^& .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

if not exist "%BACKEND_DIR%\.env" (
    echo [ERROR] Missing backend\.env file.
    echo         Copy backend\.env.example to backend\.env and fill in your credentials.
    pause
    exit /b 1
)

if not exist "%FRONTEND_DIR%\.env" (
    echo [ERROR] Missing frontend\.env file.
    echo         Copy frontend\.env.example to frontend\.env and fill in your credentials.
    pause
    exit /b 1
)

where flutter >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Flutter CLI was not found in PATH.
    pause
    exit /b 1
)

REM --- 1. Start FastAPI Backend ---
echo [1/2] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "BakeBridge Backend (FastAPI)" /D "%BACKEND_DIR%" cmd /k ".venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000"

REM Give backend a moment to start binding port 8000
timeout /t 2 /nobreak >nul

REM --- 2. Start Flutter Web Frontend ---
echo [2/2] Starting Flutter Web Admin in Chrome on http://localhost:8080 ...
start "BakeBridge Frontend (Flutter Web)" /D "%FRONTEND_DIR%" cmd /k "flutter run -d chrome --web-port=8080 --dart-define-from-file=.env"

echo.
echo ========================================================
echo   Both services have been launched in separate windows!
echo   - Backend API:    http://127.0.0.1:8000
echo   - API Health:     http://127.0.0.1:8000/api/v1/health
echo   - Admin Frontend: http://localhost:8080
echo.
echo   To stop everything, close the two opened terminal windows.
echo ========================================================
echo.
pause
