# -*- mode: python ; coding: utf-8 -*-
# Fabrique dist/Passe-Photos.exe. Utilisé par GitHub (release) et par compiler.bat.
import os

# Fichiers embarqués : icônes à la racine, et tout le dossier ressources/ s'il existe
datas = [('*.png', '.'), ('*.ico', '.')]
if os.path.isdir(os.path.join(SPECPATH, 'ressources')):
    datas.append(('ressources', 'ressources'))

a = Analysis(
    ['transfert_photos.py'],
    datas=datas,
    hiddenimports=['PIL', 'PIL.Image', 'PIL.ImageTk'],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name='Passe-Photos',
    icon=['icone.ico'],
    console=False,
    upx=False,
)
