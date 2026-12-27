# Feuille de route

Établie le 27/12/2026 d'après `transfert_photos.py` v0.6. Points relevés à la lecture du code, non testés sous Windows. L'ordre est une proposition.

## 1. À corriger en premier : risque de perte de photos

- **Écrasement possible : corrigé le 27/12/2026.** Un nom libre est maintenant cherché en boucle avant chaque copie.
- **Vérification légère avant suppression.** `verify_copy` ne compare que la taille (son commentaire annonce aussi la date). À faire : comparer le contenu, au moins avant de supprimer les originaux.

## 2. À corriger ensuite : fiabilité

- **Interface modifiée depuis un autre thread : corrigé en v0.7.**
- **Plusieurs supports branchés : corrigé en v0.7.** L'utilisateur choisit, et la source reste affichée.
- **Disques durs externes.** Seuls les lecteurs « amovibles » (type 2) sont cherchés ; un disque USB est en général vu comme fixe par Windows. À décider : les prendre en charge ou non.
- **Espace disque.** Non vérifié avant la copie.

## 3. Lisibilité et simplicité

Refait en v0.7 d'après la [maquette Figma](https://www.figma.com/design/jNvKFjl5UAW6kzpkPo0uIt) : contrastes, taille des textes, mots courants, une étape à la fois.

## 4. Distribution

- Le .exe est fabriqué par GitHub à chaque release publiée.
- Faux positifs antivirus possibles sur le .exe.

## 5. Idées pour plus tard

Aperçu des photos, détection des doublons, classement par date, icône dans la zone de notification.
