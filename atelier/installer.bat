@echo off
rem Installe l'Atelier (Electron) et met le raccourci « Atelier » sur le bureau.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer.ps1"
if not errorlevel 1 pause
