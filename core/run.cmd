@echo off
rem Run a memops core script with the first working Python 3.7+.
rem usage: run.cmd ^<script.py^> [args...]
setlocal
set "D=%~dp0"
set "S=%~1"
shift
set "ARGS="
:collect
if "%~1"=="" goto run
set "ARGS=%ARGS% %1"
shift
goto collect
:run
py -3 -c "import sys" >nul 2>&1 && (py -3 "%D%%S%"%ARGS% & exit /b 0)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 7) else 1)" >nul 2>&1 && (python "%D%%S%"%ARGS% & exit /b 0)
echo memops: Python 3.7+ not found 1>&2
exit /b 0
