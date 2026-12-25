@echo off
setlocal DisableDelayedExpansion
title QuizSpace
chcp 65001 >nul
pushd "%~dp0" || goto failed
set "mode=main.py --open"
if /i "%~1"=="--check" set "mode=main.py --check"
if /i "%~1"=="--test" set "mode=-m unittest discover -s tests -v"
if /i "%~1"=="--no-browser" set "mode=main.py"

if exist "runtime\python.exe" goto bundled
if exist ".venv\Scripts\python.exe" goto venv
py -3 -c "import sys,sqlite3;assert sys.version_info>=(3,10)" >nul 2>nul
if not errorlevel 1 goto launcher
python -c "import sys,sqlite3;assert sys.version_info>=(3,10)" >nul 2>nul
if not errorlevel 1 goto system
echo Python 3.10+ is required. You can also use QuizSpace-USB.
goto failed

:bundled
"runtime\python.exe" -I -B -X utf8 %mode%
goto done
:venv
".venv\Scripts\python.exe" -B -X utf8 %mode%
goto done
:launcher
py -3 -B -X utf8 %mode%
goto done
:system
python -B -X utf8 %mode%
:done
if errorlevel 1 goto failed
popd
exit /b 0
:failed
if "%~1"=="" pause
exit /b 1
