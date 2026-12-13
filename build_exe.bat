@echo off
rem ============================================================
rem NOVA DESK - build_exe.bat : cree NOVA-Desk.exe sur TON PC
rem (si tu preferes compiler en local au lieu de GitHub Actions)
rem Double-clic simplement. Le resultat est :
rem   dist\NOVA-Desk.exe
rem ============================================================
setlocal
set "HERE=%~dp0"
where py >nul 2>nul && (set "PY=py") || (set "PY=python")

echo === 1/4 : venv de build ===
if not exist "%HERE%nova-hud-python\.venv-build\" (
    %PY% -m venv "%HERE%nova-hud-python\.venv-build"
)
call "%HERE%nova-hud-python\.venv-build\Scripts\activate.bat"

echo === 2/4 : installation des dependances ===
python -m pip install --upgrade pip >nul
pip install -r "%HERE%nova-hud-python\requirements.txt" pyinstaller || goto :erreur

echo === 3/4 : compilation PyInstaller (2 a 5 minutes) ===
cd /d "%HERE%nova-hud-python"
pyinstaller --noconfirm --clean --onefile --windowed --name "NOVA-Desk" ^
  --icon "assets\NOVA.ico" ^
  --add-data "assets\NOVA.ico;assets" ^
  --collect-all speech_recognition ^
  --collect-all sounddevice ^
  --collect-data tzdata ^
  --hidden-import winrt.windows.media.control ^
  --hidden-import winrt.windows.foundation ^
  --hidden-import winrt.windows.foundation.collections ^
  --hidden-import winrt.windows.storage.streams ^
  main.py || goto :erreur

echo === 4/4 : termine ===
echo.
echo   NOVA-Desk.exe est pret ici : %HERE%nova-hud-python\dist\NOVA-Desk.exe
echo.
pause
exit /b 0

:erreur
echo.
echo [ERREUR] La compilation a echoue. Copie le message ci-dessus.
pause
exit /b 1
