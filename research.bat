@echo off
setlocal
cd /d "%~dp0"
uv run research %*
exit /b %ERRORLEVEL%
