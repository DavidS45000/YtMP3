---
name: YouTube MP3
description: Convertisseur YouTube vers MP3 personnel, présenté comme une setlist scotchée sur une scène sombre.
colors:
  stage: "#17161A"
  stage-raised: "#232228"
  stage-line: "#34333B"
  stage-text: "#EDEBE6"
  stage-muted: "#A6A4AD"
  stage-footer: "#111014"
  sheet: "#F7F7F4"
  sheet-rule: "#DEDCD6"
  sheet-hover: "#EFEEE9"
  ink: "#121212"
  ink-muted: "#5E5C66"
  gaffer: "#46464C"
  tape-yellow: "#F2E64A"
  tape-green: "#3DD68C"
  tape-pink: "#FF4F8B"
typography:
  display:
    fontFamily: "Barlow Condensed, Bahnschrift, sans-serif"
    fontSize: "18pt"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "0.02em"
  track-title:
    fontFamily: "Barlow Condensed, Bahnschrift, sans-serif"
    fontSize: "14pt"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "0.02em"
  body:
    fontFamily: "Barlow, Segoe UI, sans-serif"
    fontSize: "10.5pt"
    fontWeight: 400
    lineHeight: 1.3
  meta:
    fontFamily: "Barlow, Segoe UI, sans-serif"
    fontSize: "9pt"
    fontWeight: 400
    lineHeight: 1.3
  log:
    fontFamily: "Cascadia Mono, Consolas, monospace"
    fontSize: "9pt"
    fontWeight: 400
    lineHeight: 1.35
rounded:
  sheet: "2px"
  control: "6px"
  pill: "8px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "16px"
  lg: "24px"
components:
  button-primary:
    backgroundColor: "{colors.tape-yellow}"
    textColor: "{colors.ink}"
    typography: "{typography.track-title}"
    rounded: "{rounded.control}"
    padding: "0 22px"
    height: "42px"
  input-link:
    backgroundColor: "{colors.stage-raised}"
    textColor: "{colors.stage-text}"
    rounded: "{rounded.control}"
    padding: "0 14px"
    height: "42px"
  button-stage:
    backgroundColor: "transparent"
    textColor: "{colors.stage-text}"
    rounded: "{rounded.control}"
    padding: "6px 12px"
  button-sheet:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "4px 10px"
  setlist-row:
    backgroundColor: "{colors.sheet}"
    textColor: "{colors.ink}"
    typography: "{typography.track-title}"
    height: "52px"
  track-badge-active:
    backgroundColor: "{colors.tape-yellow}"
    textColor: "{colors.ink}"
    size: "34px 28px"
  track-badge-failed:
    backgroundColor: "{colors.tape-pink}"
    textColor: "{colors.ink}"
    size: "34px 28px"
---

# Design System: YouTube MP3

## Overview

**Creative North Star: "La setlist de scène"**

La file de conversion est la setlist d'un concert : une feuille blanche scotchée au gaffer
sur une scène sombre, les morceaux numérotés en capitales condensées, rayés au marqueur
quand ils sont joués. On colle des liens, on laisse la fenêtre en fond, et l'état de chaque
piste se lit d'un coup d'œil en revenant, sans lire de pourcentage.

C'est un outil (mode Operate) : la densité, la lisibilité et les gestes connus de Windows
passent avant l'expression. L'univers tient dans des détails précis, pas dans du décor :
deux bandes de gaffer, un scotch jaune sur la piste en cours, un trait de marqueur qui se
dessine de gauche à droite sur une piste prête. Refus assumé de la liste grise à barres de
progression bleues des convertisseurs habituels.

**Key Characteristics:**
- Scène charbon autour d'une seule feuille claire, qui porte toute l'information.
- Lignes denses de 52 px, numérotées, titres en Barlow Condensed capitales.
- Chaque état se lit sans la couleur : rayé (prêt), pointillé (annulé), croix (échec),
  scotch (en cours).
- Aplats seulement : pas de dégradé, pas de flou, une seule ombre (la feuille posée).
- Rien ne disparaît tant qu'on ne vide pas les terminés.

## Colors

Une scène presque noire, une feuille presque blanche, et trois couleurs de scotch réservées
aux états.

### Primary
- **Scotch jaune** (#F2E64A) : bouton « Ajouter », champ de saisie au focus, scotch du
  numéro de la piste en cours, pastille du journal pendant une conversion.

### Secondary
- **Scotch rose** (#FF4F8B) : échec seulement. Scotch du numéro en échec, lignes
  d'avertissement et d'erreur du journal, pastille du journal sur problème.

### Tertiary
- **Scotch vert** (#3DD68C) : interrupteur activé. Rien d'autre.

### Neutral
- **Scène** (#17161A) : fond de la fenêtre et barre de titre Windows.
- **Scène surélevée** (#232228) : champ de saisie, liste du débit.
- **Trait de scène** (#34333B) : bordures des contrôles posés sur la scène.
- **Texte de scène** (#EDEBE6) et **texte de scène atténué** (#A6A4AD) : libellés sur fond sombre.
- **Pied de scène** (#111014) : fond du journal déplié.
- **Feuille** (#F7F7F4) : la setlist. **Filet de feuille** (#DEDCD6) : séparateurs de lignes.
  **Feuille survolée** (#EFEEE9) : ligne survolée.
- **Encre** (#121212) et **encre atténuée** (#5E5C66) : texte sur la feuille, trait de marqueur.
- **Gaffer** (#46464C) : les deux bandes qui tiennent la feuille.

### Named Rules
**La règle du scotch.** Jaune, rose et vert sont des états, jamais de la décoration. Une
couleur de scotch qui apparaît sans état à signaler est une faute.

**La règle de l'état sans couleur.** Chaque état doit rester lisible en niveaux de gris :
le trait, la croix, le pointillé ou le scotch portent le sens, la couleur ne fait que le
renforcer.

## Typography

**Display Font:** Barlow Condensed (avec Bahnschrift)
**Body Font:** Barlow (avec Segoe UI)
**Label/Mono Font:** Cascadia Mono (avec Consolas), uniquement dans le journal déplié

**Character:** Une seule famille, en deux largeurs. La version condensée en capitales donne
la voix d'une setlist écrite au marqueur ; la version normale reste discrète pour tout le
reste. Les polices sont embarquées (licence OFL) dans `gui/assets/fonts`.

### Hierarchy
- **Display** (700, 18pt, capitales, interlettrage 102 %) : en-tête « SETLIST · N TITRES ».
- **Track title** (600, 14pt, capitales) : titre de chaque piste, numéro des pistes.
- **Brand / primary** (700, 12 à 13pt, capitales) : marque « YOUTUBE MP3 » et bouton « AJOUTER ».
- **Body** (400, 10.5pt) : libellés, réglages, état des pistes (9.5pt, 600 quand il compte).
- **Meta** (400, 9pt) : ligne d'informations sous le titre, retour d'ajout.
- **Log** (400, 9pt, mono) : journal déplié, horodatage atténué.

### Named Rules
**La règle de la famille unique.** Barlow partout, en largeur normale ou condensée. Pas de
deuxième famille, sauf le mono du journal.

## Layout

Trois bandes empilées. En haut, la scène : marque, champ de collage pleine largeur et
bouton « Ajouter », une ligne de retour réservée (18 px, pour éviter les sauts), puis la
rangée de réglages (dossier, débit, deux interrupteurs). Au centre, la feuille, qui prend
toute la hauteur restante. En bas, le journal replié sur une ligne, dépliable sur 170 px.

Marges latérales de 24 px sur la scène ; la feuille déborde de 10 px de chaque côté pour
laisser dépasser les bandes de gaffer. Lignes de setlist de 52 px : numéro dans une colonne
de 62 px, titre et ligne d'informations, état aligné à droite dans 240 px, bouton d'action
de 28 px au survol. Fenêtre de 980 × 720 par défaut, 820 × 600 au minimum ; la rangée de
réglages tient entière à la largeur minimale.

## Elevation & Depth

Plat, sauf une ombre : la feuille repose sur la scène avec une ombre douce et décalée vers
le bas, dessinée en huit couches à 4 % d'opacité. Tout le reste est en aplats ; la
profondeur vient du contraste entre scène sombre et feuille claire, pas d'ombres portées.

### Named Rules
**La règle de la feuille posée.** Une seule ombre dans toute l'application, sous la feuille.
Aucun bouton, menu ou ligne n'a d'ombre.

## Shapes

Rectangles presque droits. La feuille a 2 px d'arrondi, les contrôles 6 px, les pistes des
interrupteurs 8 px. Les seules formes inclinées sont physiques : les bandes de gaffer (−8° et
+7°) et les scotchs des numéros (−2,5° en cours, +2° en échec). Le trait de marqueur est une
courbe irrégulière, différente pour chaque piste mais stable d'un dessin à l'autre.

## Components

### Buttons
- **Shape :** rectangle à 6 px d'arrondi.
- **Primary :** « AJOUTER », aplat scotch jaune, texte encre, Barlow Condensed 13pt 700,
  42 px de haut, icône « + ». Focus : bordure feuille de 2 px.
- **Bouton de scène :** transparent, bordure trait de scène, texte de scène (dossier,
  « Journal », « Ouvrir le dossier », version de yt-dlp).
- **Bouton de feuille :** transparent, bordure #CFCDC6, texte encre (« Vider les terminés »),
  grisé quand rien n'est terminé.

### Inputs / Fields
- **Champ de liens :** scène surélevée, bordure trait de scène, 42 px, 11.5pt. Focus :
  bordure scotch jaune. Le collage d'un bloc de plusieurs liens les ajoute tous d'un coup.
- **Liste du débit :** même fond, flèche chevron, menu sur feuille avec sélection jaune.
- **Interrupteur :** piste 30 × 16, curseur rond ; activé = piste verte et curseur encre.
  Tout le libellé est cliquable.

### Setlist (signature)
- **Ligne :** 52 px, filet bas de feuille, survol en feuille survolée.
- **Numéro :** encre en attente, atténué une fois prêt ou annulé, scotch jaune en cours,
  scotch rose barré d'une croix en échec.
- **Trait de marqueur :** encre 2,8 px à bouts ronds, se dessine en 420 ms (sortie
  cubique) quand une piste devient prête ; pointillé de 1,8 px pour une piste annulée.
- **État :** à droite ; en cours, avec une barre de 4 px (pleine si le pourcentage est
  connu, segment qui défile sinon).
- **Échec :** le message d'erreur prend la ligne d'informations, en encre, en entier.
- **Bouton d'action au survol :** retirer, annuler, afficher le fichier ou relancer selon
  l'état ; toujours visible sur une piste en échec. Mêmes actions au clavier (Suppr,
  Entrée), au double-clic et dans le menu contextuel.
- **Setlist vide :** « LA SETLIST EST VIDE » en display, puis les trois façons d'ajouter.

### Journal
- **Replié :** pastille d'état, dernière ligne lisible horodatée, boutons de pied.
- **Déplié :** 170 px de mono sur pied de scène ; le « Détail technique » ajoute la sortie
  brute de yt-dlp, y compris pour les lignes déjà reçues.

## Do's and Don'ts

### Do:
- **Do** réserver le scotch jaune (#F2E64A) à l'action principale et à ce qui est en cours.
- **Do** marquer chaque changement d'état par une marque (trait, croix, scotch), jamais par un fondu.
- **Do** garder les pistes terminées visibles jusqu'à « Vider les terminés ».
- **Do** écrire les erreurs comme une consigne (« vérifie le lien ou retire-le »).

### Don't:
- **Don't** utiliser de barre de progression bleue ni de liste grise générique.
- **Don't** ajouter de dégradé, de flou ou une ombre autre que celle de la feuille.
- **Don't** utiliser la couleur seule pour porter un état.
- **Don't** introduire une deuxième famille de caractères dans l'interface.
