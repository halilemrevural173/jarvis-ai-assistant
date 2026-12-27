@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"

if exist "%~dp0.venv\Scripts\python.exe" (
    set "PY_EXE=%~dp0.venv\Scripts\python.exe"
) else (
    where python >nul 2>&1
    if %errorlevel% equ 0 (
        set "PY_EXE=python"
    ) else (
        set "PY_EXE=py"
    )
)

"%PY_EXE%" "%~dp0run_all.py" %*
if %errorlevel% neq 0 (
    echo.
    echo Program hata ile kapandi. Yukaridaki ciktiyi kontrol edin.
    pause
)