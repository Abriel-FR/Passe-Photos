# Passe-Photos

Application Windows qui copie en quelques clics les photos et vidéos d'une carte SD ou d'une clé USB vers l'ordinateur. Elle est pensée pour des personnes âgées, malvoyantes ou peu à l'aise avec l'informatique.

## Utilisation

1. Insérer la carte SD ou la clé USB.
2. Taper un nom de dossier, par exemple « Vacances été 2025 ».
3. Cliquer sur « Lancer le transfert ».

Le support est détecté automatiquement au lancement du transfert. Les photos sont copiées dans un nouveau dossier, à l'intérieur du dossier de destination. Celui-ci est `Images\Passe-Photos` par défaut. Le bouton « Modifier » permet d'en choisir un autre, qui est ensuite mémorisé.

À la fin, trois boutons permettent de voir les photos, de les supprimer du support (après confirmation) ou d'annuler le transfert.

## Lancer depuis le code

Python 3.11 sous Windows 10 ou 11 :

```
py -3.11 -m pip install -r requirements.txt
py -3.11 transfert_photos.py
```

## Publier une version

1. Sur GitHub, ouvrir « Releases », puis « Draft a new release ».
2. Créer un tag sur `main`, par exemple `v1.0`, puis cliquer sur « Publish release ».

GitHub fabrique alors `Passe-Photos.exe` et l'ajoute à la release au bout de quelques minutes.

Pour fabriquer le .exe sur son PC, lancer `compiler.bat` : il est créé dans le dossier `dist`.

## Limites connues

- Si plusieurs supports sont branchés, le premier est utilisé.
- Les disques durs externes ne sont pas détectés.

Les corrections prévues sont dans la [feuille de route](docs/FEUILLE-DE-ROUTE.md).

Icônes des boutons : [Icons8](https://icons8.com).
