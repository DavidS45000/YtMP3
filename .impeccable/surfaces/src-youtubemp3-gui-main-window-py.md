---
version: 1
slug: "src-youtubemp3-gui-main-window-py"
primary_target: "src/youtubemp3/gui/main_window.py"
related_targets: ["src/youtubemp3/gui/theme.py","src/youtubemp3/gui/setlist.py"]
---

## Scope

Fenêtre principale de YouTube MP3 (application desktop PySide6, Windows). Mode : Operate.

## Audience and job

Un seul utilisateur colle des liens YouTube, un par un ou en bloc, puis laisse l'app en fond
jusqu'à la notification de fin. Il doit lire l'état de chaque lien d'un coup d'œil, relancer un
échec, ouvrir le dossier.

## Constraints

Contrôles Qt standards (champ, boutons, liste, cases, menu contextuel). Thème appliqué par QSS
sur le style Fusion. Polices Barlow et Barlow Condensed embarquées (OFL). Interface en français.

## Direction contract

THESIS: La file est la setlist du soir : on écrit les titres, on les raye une fois joués. Refuse
la liste grise à barres de progression bleues des gestionnaires de téléchargement.

OWN-WORLD: Coque anthracite de scène #17161A ; feuille setlist #F7F7F4 tenue par deux bandes de
gaffer #46464C ; encre marqueur #121212 ; spike tape fluo : jaune #F2E64A en cours et action
principale, vert #3DD68C prêt, rose #FF4F8B échec. Barlow Condensed en capitales pour les titres,
Barlow pour l'interface. Aplats uniquement.

STORY: Il colle ou dépose des liens, chaque ligne prend son vrai titre, la piste en cours porte
le scotch jaune, une piste prête est rayée au marqueur, une notification Windows clôt la file.

FIRST VIEWPORT: Bande de scène en haut : marque, champ de collage pleine largeur et bouton
Ajouter jaune, puis réglages (dossier, qualité, playlists entières, surveillance du
presse-papiers). Au centre, la feuille blanche scotchée occupe tout l'espace : en-tête
« Setlist · N titres » et décompte, lignes numérotées denses. En pied, le journal replié sur sa
dernière ligne, dépliable.

Signature : le trait de marqueur dessiné de gauche à droite sur une piste qui devient prête ;
l'état se lit aussi sans couleur (rayé, scotché, barré).

FORM: Setlist de scène, position 5 de ma liste ordonnée. seed:c23c04d8f007d1a6

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
