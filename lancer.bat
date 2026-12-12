@echo off
rem ============================================================
rem NOVA HUD - lancer.bat
rem Double-clique sur ce fichier pour lancer NOVA HUD.
rem Il marche peu importe ou tu as extrait le dossier :
rem il se place tout seul dans le bon chemin (nova-hud-python),
rem cree le venv et installe les dependances au premier lancement,
rem puis demarre l'application. Aucun reglage de PowerShell requis.
rem ============================================================
title NOVA HUD
cd /d "%~dp0"

rem ---- 1. trouver le dossier de l'application ----
if exist "nova-hud-python\main.py" (
    cd nova-hud-python
) else if exist "main.py" (
    rem on est deja dans nova-hud-python
) else (
    echo [ERREUR] Dossier de NOVA introuvable.
    echo Place ce fichier lancer.bat a la racine du projet
    echo ^(a cote du dossier nova-hud-python^) et reessaie.
    echo.
    pause
    exit /b 1
)

rem ---- 2. verifier que Python est installe ----
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
    where py >nul 2>nul && set "PY=py"
)
if not defined PY (
    echo [ERREUR] Python n'est pas installe ou absent du PATH.
    echo Installe Python depuis https://www.python.org/downloads/
    echo et coche "Add Python to PATH" pendant l'installation.
    echo.
    pause
    exit /b 1
)

rem ---- 3. creer le venv au premier lancement ----
if not exist ".venv\Scripts\python.exe" (
    echo [NOVA] Premier lancement : creation de l'environnement...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERREUR] Impossible de creer l'environnement virtuel.
        echo.
        pause
        exit /b 1
    )
)

rem ---- 4. installer les dependances si manquantes ----
".venv\Scripts\python.exe" -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo [NOVA] Installation des dependances ^(une seule fois^)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERREUR] L'installation a echoue.
        echo Verifie ta connexion internet puis relance lancer.bat.
        echo.
        pause
        exit /b 1
    )
)

rem ---- 5. lancer NOVA HUD (le terminal se ferme tout seul) ----
echo [NOVA] Demarrage... le terminal se ferme automatiquement.
rem pythonw.exe = Python SANS fenetre noire ; NOVA tourne en fond.
start "" ".venv\Scripts\pythonw.exe" main.py
rem 4 secondes pour verifier que NOVA est bien parti :
timeout /t 4 /nobreak >nul
tasklist /FI "IMAGENAME eq pythonw.exe" 2>nul | find /I "pythonw.exe" >nul
if errorlevel 1 (
    echo [ATTENTION] NOVA n'a pas demarre. Mode diagnostic :
    echo (relance avec la console pour voir l'erreur^)
    echo.
    ".venv\Scripts\python.exe" main.py
    pause
)
exit /b 0
