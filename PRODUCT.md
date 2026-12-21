# Product

<!-- impeccable:product-schema 1 -->

## Platform

windows

## Users

Un seul utilisateur : le développeur lui-même, sur son PC Windows. Il convertit en MP3 des
morceaux trouvés sur YouTube pour les écouter hors ligne.

## Product Purpose

Transformer un ou plusieurs liens YouTube (vidéo ou playlist) en fichiers MP3 propres :
titre, artiste, chapitres et pochette intégrés, rangés dans un dossier choisi. Réussite : coller
des liens et ne plus y penser jusqu'à la notification de fin.

## Operating Context

- Deux rythmes d'usage confirmés : des titres ponctuels (un ou deux liens au fil de l'eau) et des
  sessions par lots (une dizaine de liens ou plus d'un coup).
- Pendant une conversion, la fenêtre reste en arrière-plan : l'utilisateur fait autre chose et
  attend une notification Windows à la fin.
- Les liens viennent du navigateur : copiés un par un, collés en bloc, ou glissés-déposés.

## Capabilities and Constraints

- Application desktop PySide6 (Qt Widgets), lancée sans console. Python 3.13, yt-dlp, ffmpeg.
- File d'attente multi-liens, traitée une piste à la fois. Ajout d'un lien par Entrée, collage
  d'un bloc de liens (un par ligne), glisser-déposer, surveillance optionnelle du presse-papiers.
- Pour une vidéo issue d'une playlist, choix entre la vidéo seule et la playlist entière.
- Débit MP3 au choix (128 à 320 kbit/s), dossier de sortie mémorisé.
- Journal en direct : résumé lisible replié par défaut, détail technique (yt-dlp, ffmpeg) dépliable.
- Annulation de la piste en cours ; un MP3 déjà présent n'est pas retéléchargé.
- yt-dlp doit pouvoir être mis à jour depuis l'application : YouTube casse régulièrement
  l'extraction.
- Interface en français.

## Evidence on Hand

Aucun logo ni identité existante. Les contenus affichés sont les titres réels des vidéos
YouTube converties.

## Product Principles

- Coller et oublier : ajouter un lien ne demande aucune décision quand les réglages par défaut
  conviennent.
- L'état de chaque lien se lit d'un coup d'œil, sans ouvrir le journal.
- Une erreur dit quoi faire, pas seulement ce qui a échoué.
- Rien ne bloque la saisie : on peut ajouter des liens pendant qu'une conversion tourne.
