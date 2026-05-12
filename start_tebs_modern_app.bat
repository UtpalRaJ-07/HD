@echo off
cd /d "%~dp0"

set "PY_EXE="
if exist ".venv311\Scripts\python.exe" (
  set "PY_EXE=.venv311\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
  set "PY_EXE=.venv\Scripts\python.exe"
)

if not defined PY_EXE (
  echo Python virtual environment not found.
  echo Run install_windows_py311.ps1 ^(recommended^) or install_windows.ps1 first.
  pause
  exit /b 1
)

if not exist "tebs_ui\node_modules" (
  echo Installing frontend dependencies...
  pushd tebs_ui
  call npm install
  if errorlevel 1 (
    popd
    echo npm install failed.
    pause
    exit /b 1
  )
  popd
)

echo Cleaning up ghost background processes on port 8000...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000" ^| findstr "LISTENING"') do (
  taskkill /F /PID %%a >nul 2>&1
)

start "TEBS Backend" cmd /k "cd /d ""%~dp0"" && ""%PY_EXE%"" -m uvicorn tebs_backend:app --host 127.0.0.1 --port 8000"
start "TEBS UI" cmd /k "cd /d ""%~dp0tebs_ui"" && npm run dev"

echo TEBS HUMDETECTOR services started.
echo Backend: http://127.0.0.1:8000
echo Frontend: http://127.0.0.1:5173
