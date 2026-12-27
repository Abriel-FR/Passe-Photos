# Feuille de route

Établie le 27/12/2026 d'après `transfert_photos.py` v0.6. Points relevés à la lecture du code, non testés sous Windows. L'ordre est une proposition.

## 1. À corriger en premier : risque de perte de photos

- **Écrasement possible.** Quand un nom existe déjà, la copie devient `nom_i.ext`, sans vérifier que ce second nom est libre. En réutilisant le même nom de dossier plusieurs fois, une photo déjà transférée peut être remplacée sans avertissement. Logique de nommage reproduite à part : au 3e transfert, la photo du 2e a disparu. À faire : chercher un nom libre en boucle.
- **Vérification légère avant suppression.** `verify_copy` ne compare que la taille (son commentaire annonce aussi la date). À faire : comparer le contenu, au moins avant de supprimer les originaux.

## 2. À corriger ensuite : fiabilité

- **Interface modifiée depuis un autre thread.** `_run_transfer` et `_rollback_transfer` appellent `_log` et `messagebox` directement, alors que Tkinter attend ces appels sur le thread principal. Risque de blocage. À faire : passer par `self.after`.
- **Plusieurs supports branchés.** Le premier est pris d'office, ce n'est signalé que dans le journal. À faire : demander lequel utiliser.
- **Disques durs externes.** Seuls les lecteurs « amovibles » (type 2) sont cherchés ; un disque USB est en général vu comme fixe par Windows. À décider : les prendre en charge ou non.
- **Espace disque.** Non vérifié avant la copie.

## 3. Lisibilité et simplicité

- **Contrastes sous 4,5:1** : texte secondaire sur carte 3,5 ; blanc sur bouton bleu 3,2 ; lignes INFO du journal 2,6.
- **Textes petits** : titres de section, journal et « Fermer l'application » en 13.
- **Mots techniques** : « Rollback » apparaît dans le journal.
- **Message trompeur** : après une annulation, le journal propose de « remettre [les fichiers] sur le support », alors que le bouton efface seulement les copies.

## 4. Distribution

- Publier le .exe dans les Releases GitHub.
- Faux positifs antivirus possibles sur le .exe.

## 5. Idées pour plus tard

Aperçu des photos, détection des doublons, classement par date, historique des transferts, icône dans la zone de notification.
