@echo off
rem Ouvre l'Atelier dans sa propre fenêtre (application Electron, dossier app\).
cd /d "%~dp0app"
if not exist "node_modules\electron\dist\electron.exe" (
  echo Electron n'est pas installe. Dans ce dossier, tape : npm install
  pause
  exit /b 1
)
start "" "node_modules\electron\dist\electron.exe" .
