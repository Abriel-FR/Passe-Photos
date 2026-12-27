@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3.11 -m pip install -r requirements-build.txt || exit /b 1
py -3.11 -m PyInstaller --noconfirm Passe-Photos.spec
