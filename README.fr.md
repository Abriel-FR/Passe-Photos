<p align="center"><img src="docs/images/icone.png" width="96" alt="Icône de Passe-Photos"></p>

<h1 align="center">Passe-Photos</h1>

<p align="center"><a href="README.md">English</a> | <b>Français</b></p>

Application Windows qui copie en quelques clics les photos et vidéos d'une carte photo ou d'une clé USB vers l'ordinateur. Elle est pensée pour des personnes âgées, malvoyantes ou peu à l'aise avec l'informatique : gros textes, couleurs contrastées, une seule étape à la fois.

## Télécharger

Prendre `Passe-Photos.exe` dans la [dernière version](../../releases/latest), puis double-cliquer dessus. Il n'y a rien à installer. Fonctionne sous Windows 10 et 11 (64 bits).

## Utilisation

| 1. Brancher la carte ou la clé | 2. Nommer le dossier |
|---|---|
| <img src="docs/images/choix.png" width="400" alt="Choix entre deux cartes branchées"> | <img src="docs/images/nom-du-dossier.png" width="400" alt="214 photos trouvées, champ pour le nom du dossier"> |
| Elle est détectée toute seule. S'il y en a plusieurs, on choisit laquelle copier. | Par exemple « Vacances été 2025 », puis « Copier les photos ». |

| 3. Laisser copier | 4. C'est fini |
|---|---|
| <img src="docs/images/copie.png" width="400" alt="Copie en cours, avec un anneau de progression"> | <img src="docs/images/fin.png" width="400" alt="Copie terminée, avec les choix de fin"> |
| L'anneau se remplit autour de l'icône. On peut arrêter à tout moment. | Voir les photos, en copier d'autres depuis une autre carte, ou fermer. |

- Les photos vont dans `Images\Passe-Photos` par défaut. « Changer » permet de choisir un autre endroit, qui est ensuite mémorisé.
- Une photo déjà présente n'est jamais écrasée : la nouvelle reçoit un autre nom.
- « Effacer de la carte » et « Annuler la copie » demandent toujours une confirmation.

## Journal

Tout est noté dans `%LOCALAPPDATA%\Passe-Photos\journal`, sur l'ordinateur seulement :

- `journal-AAAA-MM.txt` : chaque étape, chaque fichier copié et chaque erreur, un fichier par mois ;
- `transferts.csv` : une ligne par copie, effacement ou annulation, à ouvrir dans Excel.

Pour ouvrir ce dossier : « Voir le détail » puis « Ouvrir le dossier du journal », ou Ctrl+J à tout moment.

## Pourquoi les disques durs externes ne sont pas détectés

C'est volontaire. Un disque dur externe contient souvent des sauvegardes et des milliers d'images en vrac. Or l'application propose d'effacer les photos de la source après la copie : une erreur sur un tel disque pourrait faire perdre des années de souvenirs. Elle ne cherche donc que les supports que Windows classe comme amovibles, en général les cartes photo et les clés USB.

## Limites connues

- Windows ou l'antivirus peut afficher un avertissement au premier lancement : voir [Alertes antivirus](#alertes-antivirus).

Les corrections prévues sont dans la [feuille de route](docs/FEUILLE-DE-ROUTE.md).

## Alertes antivirus

Certains antivirus signalent `Passe-Photos.exe`. Le 27 décembre 2026, [VirusTotal](https://www.virustotal.com/gui/file/64aa9e95157a01fc8df456580885aff78fd2f78fc77ccf3dadf742b38cfad9d7) affichait 3 alertes sur 70 pour la version 1.0.0 : Bkav Pro, DeepInstinct et SecureAge. Le résultat peut changer avec le temps et d'une version à l'autre.

Il s'agit probablement de fausses alertes. Le .exe est fabriqué avec PyInstaller, un outil courant que des auteurs de virus utilisent aussi, et il n'est pas signé. Nous ne pouvons pas le prouver pour chaque antivirus, voici donc ce que chacun peut vérifier :

- tout le code source est dans ce dépôt ;
- le .exe de chaque release est fabriqué par GitHub à partir de ce code, et les [journaux de fabrication](../../actions) sont publics ;
- on peut le fabriquer sur son propre PC, comme expliqué plus bas.

En cas de doute, mieux vaut ne pas lancer le .exe.

## Pour les développeurs

Lancer depuis le code, avec Python 3.11 sous Windows 10 ou 11 :

```
py -3.11 -m pip install -r requirements.txt
py -3.11 transfert_photos.py
```

Publier une version :

1. Sur GitHub, ouvrir « Releases », puis « Draft a new release ».
2. Créer un tag sur `main`, par exemple `v1.0`, puis cliquer sur « Publish release ».

GitHub fabrique alors `Passe-Photos.exe` et l'ajoute à la release au bout de quelques minutes. Pour le fabriquer sur son PC, lancer `compiler.bat` : il est créé dans le dossier `dist`.

## Licence

© 2026 Abriel. Passe-Photos est un logiciel libre, sous [licence GNU GPL v3](LICENSE). Tout le monde peut l'utiliser, le modifier et le partager. Toute version diffusée, même modifiée, doit rester sous cette licence, avec son code source disponible.

Police : [Atkinson Hyperlegible](https://www.brailleinstitute.org/freefont/), sous licence OFL (`ressources/polices/OFL.txt`).
