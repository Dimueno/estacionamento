@echo off
rem Abre o sistema de estacionamento (precisa do Python 3.10+ instalado).
cd /d "%~dp0"
where py >nul 2>nul && (py iniciar.py) || (python iniciar.py)
if errorlevel 1 pause
