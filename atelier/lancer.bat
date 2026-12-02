@echo off
chcp 65001 >nul
title Atelier - editeur de maps Gmod
cd /d "%~dp0"

set PY=
where python >nul 2>nul && set PY=python
if not defined PY where py >nul 2>nul && set PY=py -3
if not defined PY (
  echo.
  echo  Python est introuvable.
  echo  Installe Python 3.10 ou plus depuis https://www.python.org/downloads/
  echo  et coche bien la case « Add Python to PATH » pendant l'installation.
  echo.
  pause
  exit /b 1
)

%PY% -c "import srctools" >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Il manque le module srctools ^(lecture des maps Source^).
  echo  Pour l'installer, tape dans PowerShell :   %PY% -m pip install srctools
  echo.
  pause
  exit /b 1
)

echo.
echo  L'Atelier demarre... la page va s'ouvrir dans ton navigateur.
echo  Laisse cette fenetre ouverte pendant que tu travailles. Ferme-la pour arreter l'Atelier.
echo.
start "" http://localhost:8765
%PY% serveur.py --port 8765
echo.
echo  L'Atelier s'est arrete (ou il tournait deja dans une autre fenetre).
pause
