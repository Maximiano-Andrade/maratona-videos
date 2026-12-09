@echo off
REM Gera dist\MaratonaVideos\MaratonaVideos.exe (sem janela de console).
REM Usa --onedir (pasta) em vez de --onefile: cada clique no menu do Explorer
REM abre o programa, e no modo pasta ele inicia bem mais rapido.
cd /d "%~dp0"
REM Usa o lancador "py" se existir; senao, "python".
set "PY=python"
where py >nul 2>nul && set "PY=py"
if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv || goto :erro
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller pillow || goto :erro

REM 1) Icones sobrepostos + DLL do Explorer (overlay\build)
".venv\Scripts\python.exe" tools\build_overlay.py || goto :erro

REM 2) Executavel
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed ^
    --name MaratonaVideos ^
    --add-data "overlay\build;overlay" ^
    --collect-all winrt ^
    --exclude-module PIL ^
    main.py || goto :erro

echo.
echo Pronto! Executavel gerado em: dist\MaratonaVideos\MaratonaVideos.exe
echo Copie a pasta dist\MaratonaVideos inteira para um lugar fixo e execute o .exe.
pause
exit /b 0
:erro
echo.
echo O build falhou. Se o erro for "acesso negado" na pasta dist, o Explorer
echo esta usando a DLL dos icones: rode "MaratonaVideos.exe desinstalar" ou
echo reinicie o Explorer antes de gerar de novo.
pause
exit /b 1
