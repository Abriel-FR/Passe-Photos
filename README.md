<p align="center"><img src="docs/images/icone.png" width="96" alt="Passe-Photos icon"></p>

<h1 align="center">Passe-Photos</h1>

<p align="center"><b>English</b> | <a href="README.fr.md">Français</a></p>

A Windows app that copies photos and videos from a camera card or USB stick to the computer in a few clicks. It is made for people who are older, have low vision or are not comfortable with computers: large text, strong contrast, one step at a time.

The app itself is in French.

## Download

Get `Passe-Photos.exe` from the [latest release](../../releases/latest) and double-click it. There is nothing to install. It runs on Windows 10 and 11 (64-bit).

## How it works

| 1. Plug in the card or USB stick | 2. Name the folder |
|---|---|
| <img src="docs/images/choix.png" width="400" alt="Choosing between two connected cards"> | <img src="docs/images/nom-du-dossier.png" width="400" alt="214 photos found, with a field for the folder name"> |
| It is detected automatically. If there are several, you choose which one to copy. | For example "Vacances été 2025", then "Copier les photos" (copy the photos). |

| 3. Let it copy | 4. Done |
|---|---|
| <img src="docs/images/copie.png" width="400" alt="Copy in progress, with a progress ring"> | <img src="docs/images/fin.png" width="400" alt="Copy finished, with the closing choices"> |
| The ring fills up around the icon. You can stop at any time. | View the photos, copy more from another card, or close the app. |

- Photos go to `Pictures\Passe-Photos` by default. "Changer" (change) lets you pick another location, which is then remembered.
- An existing photo is never overwritten: the new one gets a different name.
- "Effacer de la carte" (erase from the card) and "Annuler la copie" (undo the copy) always ask for confirmation.

## Log

Everything is recorded in `%LOCALAPPDATA%\Passe-Photos\journal`, on the computer only:

- `journal-YYYY-MM.txt`: every step, copied file and error, one file per month;
- `transferts.csv`: one line per copy, erase or undo, ready to open in Excel.

To open this folder, click "Voir le détail" then "Ouvrir le dossier du journal", or press Ctrl+J at any time.

## Why external hard drives are not detected

This is on purpose. An external hard drive often holds backups and thousands of unsorted images. Since the app offers to erase the photos from the source after copying, a mistake on such a drive could wipe out years of memories. The app therefore only looks for devices that Windows classes as removable, usually camera cards and USB sticks.

## Known limits

- Windows or your antivirus may show a warning on first launch: see [Antivirus warnings](#antivirus-warnings).

Planned fixes are in the [roadmap](docs/FEUILLE-DE-ROUTE.md) (in French).

## Antivirus warnings

Some antivirus engines flag `Passe-Photos.exe`. On 27 December 2026, [VirusTotal](https://www.virustotal.com/gui/file/64aa9e95157a01fc8df456580885aff78fd2f78fc77ccf3dadf742b38cfad9d7) showed 3 detections out of 70 for version 1.0.0: Bkav Pro, DeepInstinct and SecureAge. The result can change over time and from one version to the next.

This is probably a false positive. The .exe is built with PyInstaller, a common tool that is also used by malware authors, and it is not signed. We cannot prove it for each engine, so here is what you can check yourself:

- all the source code is in this repository;
- the .exe in each release is built by GitHub from that code, and the [build logs](../../actions) are public;
- you can build it on your own PC, as explained below.

If you are not comfortable with this, do not run the .exe.

## For developers

To run from source, with Python 3.11 on Windows 10 or 11:

```
py -3.11 -m pip install -r requirements.txt
py -3.11 transfert_photos.py
```

To publish a version:

1. On GitHub, open "Releases", then "Draft a new release".
2. Create a tag on `main`, such as `v1.0`, then click "Publish release".

GitHub then builds `Passe-Photos.exe` and adds it to the release within a few minutes. To build it on your own PC, run `compiler.bat`: the file is created in the `dist` folder.

## License

© 2026 Abriel. Passe-Photos is free software under the [GNU GPL v3](LICENSE). Anyone can use, change and share it. Any version that is distributed, even a modified one, must stay under this license, with its source code available.

Font: [Atkinson Hyperlegible](https://www.brailleinstitute.org/freefont/), under the OFL license (`ressources/polices/OFL.txt`).
