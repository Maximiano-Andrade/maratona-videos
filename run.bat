@echo off
REM Executa o app em modo desenvolvimento (cria o ambiente virtual na 1a vez).
cd /d "%~dp0"
REM Usa o lancador "py" se existir; senao, "python".
set "PY=python"
where py >nul 2>nul && set "PY=py"
if not exist ".venv\Scripts\python.exe" (
    echo Criando ambiente virtual...
    %PY% -m venv .venv || goto :erro
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :erro
)
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0
:erro
echo.
echo Falhou. Verifique se o Python 3.10+ esta instalado e no PATH.
pause
exit /b 1
