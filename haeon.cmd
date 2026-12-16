@echo off
setlocal
set "PYTHONUTF8=1"
python -B "%~dp0cli\haeon.py" %*
exit /b %errorlevel%
