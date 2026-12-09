@echo off
rem cdk: the C/C++ DevKit command line (Windows). Put it on your PATH with:
rem   cdk.cmd install-cli
setlocal
set "CDK_ROOT=%~dp0"
set "CDK_HERE=%CD%"
if not exist "%CDK_ROOT%.venv\.deps-ok" goto setup
fc /b "%CDK_ROOT%requirements.txt" "%CDK_ROOT%.venv\.deps-ok" >nul 2>nul || goto setup
goto run
:setup
rem First run, or the app was updated: set up Python, then come back to this folder.
call "%CDK_ROOT%_common.bat" 1>&2 || exit /b 1
cd /d "%CDK_HERE%"
:run
"%CDK_ROOT%.venv\Scripts\python.exe" "%CDK_ROOT%cdk.py" %*
exit /b %errorlevel%
