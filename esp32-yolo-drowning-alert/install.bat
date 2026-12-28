@echo off
cd /d "%~dp0"
py -3.11 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install --upgrade pip || goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
echo Setup complete. If CUDA is required, install a compatible PyTorch CUDA build first.
pause
exit /b 0
:fail
echo Setup failed. Check Python 3.11 and internet connection.
pause
exit /b 1
