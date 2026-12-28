@echo off
rem Abre a app a partir do codigo. Precisa de Python 3.11 ou mais recente.
cd /d "%~dp0"
if exist .venv\ready goto run
echo Setting up. This happens only once and takes a few minutes.
py -3 -m venv .venv 2>nul || python -m venv .venv || goto nopython
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt || goto failed
echo ok> .venv\ready
:run
start "" .venv\Scripts\pythonw.exe app\ditado.py
exit /b 0
:nopython
echo Python is missing. Install it from https://www.python.org/downloads/ and open this file again.
pause
exit /b 1
:failed
echo The setup did not finish. Check your internet and open this file again.
pause
exit /b 1
