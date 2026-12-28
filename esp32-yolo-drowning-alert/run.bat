@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  .venv\Scripts\python.exe app_v2.py %*
) else (
  python app_v2.py %*
)
pause
