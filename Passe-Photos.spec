# -*- mode: python ; coding: utf-8 -*-
# Fabrique dist/Passe-Photos.exe. Utilisé par GitHub (release) et par compiler.bat.
import os
import re

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
)

# Fichiers embarqués : icônes à la racine, et tout le dossier ressources/ s'il existe
datas = [('*.png', '.'), ('*.ico', '.')]
if os.path.isdir(os.path.join(SPECPATH, 'ressources')):
    datas.append(('ressources', 'ressources'))

# Fiche d'identité du .exe (clic droit > Propriétés > Détails).
# Le numéro vient de APP_VERSION, dans transfert_photos.py.
with open(os.path.join(SPECPATH, 'transfert_photos.py'), encoding='utf-8') as f:
    version = re.search(r'^APP_VERSION\s*=\s*"v?(\d+(?:\.\d+){0,3})"', f.read(), re.M).group(1)
numeros = tuple(([int(n) for n in version.split('.')] + [0, 0, 0])[:4])
fiche = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numeros, prodvers=numeros),
    kids=[
        StringFileInfo([StringTable('040C04B0', [  # français, Unicode
            StringStruct('CompanyName', 'Abriel'),
            StringStruct('FileDescription', 'Passe-Photos'),
            StringStruct('FileVersion', version),
            StringStruct('InternalName', 'Passe-Photos'),
            StringStruct('LegalCopyright', '© 2026 Abriel, licence GNU GPL v3'),
            StringStruct('OriginalFilename', 'Passe-Photos.exe'),
            StringStruct('ProductName', 'Passe-Photos'),
            StringStruct('ProductVersion', version),
        ])]),
        VarFileInfo([VarStruct('Translation', [0x040C, 1200])]),
    ],
)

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
    version=fiche,
    console=False,
    upx=False,
)
