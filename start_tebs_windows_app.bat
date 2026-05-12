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

"%PY_EXE%" tebs_windows_app.py
