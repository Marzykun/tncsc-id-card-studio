@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title TNCSC ID Card Studio v2.0 - One-Click Setup

echo ======================================================
echo   TNCSC ID Card Studio v2.0 - First-Time Setup
echo ======================================================
echo.

set "PY_CMD="
set "PY_ARGS="

echo [1/5] Checking for Python 3.10+...
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
    if !errorlevel!==0 (
        set "PY_CMD=py"
        set "PY_ARGS=-3"
        goto :found_python
    )
)

where python >nul 2>&1
if %errorlevel%==0 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
    if !errorlevel!==0 (
        set "PY_CMD=python"
        goto :found_python
    )
)

for %%D in (
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
    "%ProgramFiles%\Python313\python.exe"
    "%ProgramFiles%\Python312\python.exe"
    "%ProgramFiles%\Python311\python.exe"
    "%ProgramFiles%\Python310\python.exe"
) do (
    if exist %%D (
        %%D -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
        if !errorlevel!==0 (
            set "PY_CMD=%%~D"
            goto :found_python
        )
    )
)

echo Python 3.10+ was not found. Attempting install via winget...
where winget >nul 2>&1
if not %errorlevel%==0 (
    echo ERROR: Install Python 3.12 from https://www.python.org/downloads/ and re-run Setup.bat.
    pause
    exit /b 1
)
winget install -e --id Python.Python.312 --scope user --accept-source-agreements --accept-package-agreements
for %%D in (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%ProgramFiles%\Python312\python.exe"
) do (
    if exist %%D (
        set "PY_CMD=%%~D"
        goto :found_python
    )
)
echo Restart this window and run Setup.bat again after Python finishes installing.
pause
exit /b 1

:found_python
echo Found Python: %PY_CMD% %PY_ARGS%
echo.

echo [2/5] Creating virtual environment (.venv)...
if not exist "%~dp0.venv\Scripts\python.exe" (
    "%PY_CMD%" %PY_ARGS% -m venv "%~dp0.venv"
    if not %errorlevel%==0 (
        echo ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
)
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
echo.

echo [3/5] Installing packages (Pillow, NumPy, PyPDFium2, pywebview)...
"%VENV_PY%" -m pip install --upgrade pip --quiet
"%VENV_PY%" -m pip install -r "%~dp0requirements.txt"
if not %errorlevel%==0 (
    echo ERROR: Dependency installation failed. Check internet connectivity and retry.
    pause
    exit /b 1
)
echo.

echo [4/5] Verifying built-in Windows Arial font...
if exist "%WINDIR%\Fonts\arial.ttf" (
    echo Built-in Windows Arial font ready (no third-party font download needed).
) else (
    echo NOTE: Windows Arial not found; Segoe UI, Calibri, or assets\fonts\LiberationSans will be used.
)
echo.

echo [5/5] Verifying runtime and creating Desktop shortcut...
"%VENV_PY%" -c "import PIL, numpy, pypdfium2, webview; print('All v2.0 dependencies verified!')"
if not %errorlevel%==0 (
    echo ERROR: Dependency check failed.
    pause
    exit /b 1
)

set "APP_DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$dir = $env:APP_DIR.TrimEnd('\'); $ws = New-Object -ComObject WScript.Shell; $desk = [Environment]::GetFolderPath('Desktop'); $lnk = $ws.CreateShortcut((Join-Path $desk 'TNCSC ID Card Studio.lnk')); $lnk.TargetPath = (Join-Path $dir 'TNCSC_ID_Card.vbs'); $lnk.WorkingDirectory = $dir; $ico = Join-Path $dir 'assets\icon.ico'; if (Test-Path $ico) { $lnk.IconLocation = $ico }; $lnk.Save()" >nul 2>&1

echo.
echo ======================================================
echo   Setup complete! Launching TNCSC ID Card Studio v2.0
echo ======================================================
timeout /t 2 >nul
wscript.exe //B //Nologo "%~dp0TNCSC_ID_Card.vbs"
endlocal
