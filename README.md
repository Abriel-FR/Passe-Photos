# Passe-Photos

Application Windows qui copie en quelques clics les photos et vidéos d'une carte SD ou d'une clé USB vers l'ordinateur. Elle est pensée pour des personnes âgées, malvoyantes ou peu à l'aise avec l'informatique.

## Utilisation

1. Brancher la carte photo ou la clé USB : elle est détectée toute seule. S'il y en a plusieurs, choisir laquelle copier.
2. Taper un nom de dossier, par exemple « Vacances été 2025 ».
3. Cliquer sur « Copier les photos ».

Le nom de la carte ou de la clé utilisée reste affiché à gauche. Les photos sont copiées dans un nouveau dossier, dans `Images\Passe-Photos` par défaut. Le bouton « Changer » permet de choisir un autre endroit, qui est ensuite mémorisé.

À la fin, on peut voir les photos, en copier d'autres depuis une autre carte, fermer l'application, effacer les photos de la carte (après confirmation) ou annuler la copie.

## Journal

Tout est noté dans `%LOCALAPPDATA%\Passe-Photos\journal`, sur l'ordinateur seulement :

- `journal-AAAA-MM.txt` : chaque étape, chaque fichier copié et chaque erreur, un fichier par mois ;
- `transferts.csv` : une ligne par copie, effacement ou annulation, à ouvrir dans Excel.

Pour ouvrir ce dossier : « Voir le détail » puis « Ouvrir le dossier du journal », ou Ctrl+J à tout moment.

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

- Les disques durs externes ne sont pas détectés.

Les corrections prévues sont dans la [feuille de route](docs/FEUILLE-DE-ROUTE.md).

Police : [Atkinson Hyperlegible](https://www.brailleinstitute.org/freefont/), sous licence OFL (`ressources/polices/OFL.txt`).
