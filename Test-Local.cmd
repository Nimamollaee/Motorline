@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
set "FOUND="
set "CHECK=import sys,struct; sys.exit(0 if sys.version_info[:2] in ((3,13),(3,12)) and struct.calcsize('P') == 8 else 1)"
if exist ".venv\Scripts\python.exe" goto ready

echo Looking for 64-bit Python 3.13 or 3.12...
py -3.13 -c "%CHECK%" >nul 2>nul
if not errorlevel 1 goto use313
call :tryexe "%LocalAppData%\Programs\Python\Python313\python.exe"
if defined FOUND goto useexe
call :tryexe "%ProgramFiles%\Python313\python.exe"
if defined FOUND goto useexe
py -3.12 -c "%CHECK%" >nul 2>nul
if not errorlevel 1 goto use312
call :tryexe "%LocalAppData%\Programs\Python\Python312\python.exe"
if defined FOUND goto useexe
call :tryexe "%ProgramFiles%\Python312\python.exe"
if defined FOUND goto useexe
call :tryexe "python"
if defined FOUND goto useexe
goto missing

:tryexe
"%~1" -c "%CHECK%" >nul 2>nul
if not errorlevel 1 set "FOUND=%~1"
exit /b

:use313
py -3.13 -m venv .venv
if errorlevel 1 goto problem
goto ready

:use312
py -3.12 -m venv .venv
if errorlevel 1 goto problem
goto ready

:useexe
"%FOUND%" -m venv .venv
if errorlevel 1 goto problem

:ready
".venv\Scripts\python.exe" --version
".venv\Scripts\python.exe" local_check.py
if errorlevel 1 goto problem
exit /b 0

:missing
echo Could not find 64-bit Python 3.13 or 3.12. Here is what Windows can find:
py -0p
where python
echo For a custom installation, run its python.exe -m venv .venv in the Motorline folder and reopen this file.
pause
exit /b 1

:problem
echo The local run stopped. Check the message above. No code was uploaded.
pause
exit /b 1
