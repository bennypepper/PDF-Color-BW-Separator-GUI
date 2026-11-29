@echo off
setlocal
if exist "%~dp0PDF_Color_BW_Separator.exe" (
    start "" "%~dp0PDF_Color_BW_Separator.exe" %*
    exit /b 0
)
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0gui.py" %*
    exit /b 0
)
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "%~dp0gui.py" %*
) else (
    python "%~dp0gui.py" %*
)
