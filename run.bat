@echo off
rem Launch the CPU Scheduling Simulator with the project's own virtual environment.
setlocal
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo The virtual environment "venv" was not found in "%CD%".
    echo Create it once with:
    echo     python -m venv venv
    echo     venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

"venv\Scripts\python.exe" main.py %*
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" (
    echo.
    echo The simulator exited with error code %EXIT_CODE%.
    pause
)
endlocal & exit /b %EXIT_CODE%
