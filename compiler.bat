@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3.11 -m pip install -r requirements.txt pyinstaller || exit /b 1
py -3.11 -m PyInstaller --onefile --windowed --name "Passe-Photos" --icon=icone.ico --add-data "icone.ico;." --add-data "icone.png;." --add-data "icons8-opened-folder-50.png;." --add-data "icons8-delete-50.png;." --add-data "icons8-restart-50.png;." --hidden-import PIL --hidden-import PIL.Image --hidden-import PIL.ImageTk transfert_photos.py
