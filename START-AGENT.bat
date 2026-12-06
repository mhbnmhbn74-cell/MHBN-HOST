@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
 echo [LOI] Chua cai Python 3.10+.
 pause
 exit /b 1
)
python -m pip install -r requirements-agent.txt
if not exist agent-config.bat (
 echo Hay copy agent-config.example.bat thanh agent-config.bat va sua URL/token.
 pause
 exit /b 1
)
call agent-config.bat
