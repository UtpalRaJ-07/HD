@echo off
cd /d "%~dp0"
set "PY_EXE="

if exist ".venv311\Scripts\python.exe" (
  set "PY_EXE=.venv311\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
  set "PY_EXE=.venv\Scripts\python.exe"
)

if defined PY_EXE (
  "%PY_EXE%" desktop_app.py
) else (
  python desktop_app.py
)
