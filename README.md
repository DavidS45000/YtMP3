# YouTube MP3

Application desktop personnelle (Windows) qui convertit une vidéo ou une playlist YouTube en MP3,
avec le titre, l'artiste, les chapitres et la pochette intégrés au fichier.

Repose sur [yt-dlp](https://github.com/yt-dlp/yt-dlp) pour l'extraction et sur ffmpeg pour la
conversion. Interface en PySide6.

> Usage personnel uniquement. Les conditions d'utilisation de YouTube interdisent le
> téléchargement hors YouTube Premium. Ne convertir que des contenus libres de droits ou dont on
> détient les droits.

## Prérequis

| Outil | Rôle | Installation |
| --- | --- | --- |
| Python 3.13+ | Exécution | Fourni par `uv` (voir ci-dessous) |
| [uv](https://docs.astral.sh/uv/) | Environnement virtuel | `winget install --id astral-sh.uv -e` |
| ffmpeg + ffprobe | Conversion MP3, pochette | `winget install --id Gyan.FFmpeg -e` |
| Node.js ou Deno | Requis par yt-dlp pour YouTube | `winget install --id OpenJS.NodeJS.LTS -e` |

L'application trouve ffmpeg dans le `PATH`, ou à défaut dans les dossiers de winget : pas besoin
de rouvrir la session après l'installation.

## Installation

```powershell
uv python install 3.13
& (uv python find 3.13) -m venv .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
```

Le venv est créé par le module `venv` standard, **pas par `uv venv`** : uv 0.12 pose un
`pythonw.exe` en mode console, ce qui ouvre une fenêtre CMD à chaque lancement de l'application.
Le `venv` standard installe aussi pip, dont la mise à jour de yt-dlp depuis l'application a besoin.

## Lancement

```powershell
.venv\Scripts\youtubemp3.exe
```

L'exécutable est sans console. Un raccourci Windows peut pointer directement dessus, avec
l'icône `src\youtubemp3\gui\assets\icon.ico`.

### La setlist

Chaque lien ajouté devient une ligne de la setlist ; les conversions s'enchaînent une par une
pendant qu'on continue d'en ajouter. Quatre façons d'ajouter des liens :

- coller un lien dans le champ puis Entrée ou « Ajouter » ;
- coller un bloc de plusieurs liens (un par ligne, ou séparés par des espaces) : tous sont ajoutés ;
- glisser-déposer des liens ou du texte sur la fenêtre ;
- activer « Surveiller le presse-papiers » : chaque lien YouTube copié rejoint la setlist.

Un lien déjà en attente ou en cours est ignoré ; un retour sous le champ dit ce qui a été ajouté.
Le titre réel de chaque lien s'affiche dès qu'il est lu, avant même la conversion.

État d'une piste, lisible sans la couleur : numéro scotché en jaune pendant la conversion, titre
rayé au marqueur une fois le MP3 prêt, croix sur fond rose en cas d'échec (le message dit quoi
faire), rayure en pointillé si annulée. Au survol, un bouton par ligne retire, annule, affiche le
fichier dans l'Explorateur ou relance ; mêmes actions avec Suppr, Entrée, double-clic ou clic
droit. « Vider les terminés » retire les pistes prêtes et annulées, les échecs restent.

Quand la setlist est terminée, une notification Windows donne le bilan : la fenêtre peut rester
en arrière-plan.

### Réglages

En haut de la fenêtre : dossier de sortie (par défaut `~/Music/YouTube MP3`), débit MP3 (par
défaut 320 kbit/s, le maximum du format), « Playlists entières » (pour un lien de vidéo issue
d'une playlist, convertir toute la playlist, dans un sous-dossier à son nom, pistes numérotées) et
la surveillance du presse-papiers. Tout est mémorisé d'une session à l'autre, taille de fenêtre
comprise. Les réglages s'appliquent aux liens ajoutés ensuite.

Le meilleur flux audio de YouTube (Opus ou AAC, environ 130 à 160 kbit/s) est toujours choisi
comme source. Le passer en MP3 à 320 kbit/s n'ajoute pas de qualité à la source, mais c'est le
réencodage qui en perd le moins ; compter environ 2,4 Mo par minute.

Un MP3 déjà présent n'est ni retéléchargé ni réécrit : relancer une playlist ne récupère que les
pistes manquantes.

### Journal

Le pied de fenêtre affiche la dernière ligne du journal, avec une pastille jaune pendant une
conversion et rose après un problème. « Journal » le déplie ; « Détail technique » y ajoute la
sortie brute de yt-dlp et ffmpeg.

## Maintenance

YouTube modifie régulièrement son site, ce qui casse yt-dlp jusqu'à sa prochaine version. Symptôme :
des vidéos qui se convertissaient échouent toutes. Remède : bouton « yt-dlp … » en pied de fenêtre, puis
relancer l'application. Équivalent en ligne de commande :

```powershell
uv pip install --python .venv\Scripts\python.exe --upgrade "yt-dlp[default]"
```

Le journal complet (niveau DEBUG pour l'application) est aussi écrit sur disque :
`%LOCALAPPDATA%\youtubemp3\YouTube MP3\youtubemp3.log`.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -m "not integration"   # rapides, hors réseau
.venv\Scripts\python.exe -m pytest                        # complets, YouTube et ffmpeg réels
.venv\Scripts\ruff.exe check . ; .venv\Scripts\ruff.exe format --check .
```

Les tests d'intégration convertissent une vraie vidéo de 19 secondes (« Me at the zoo ») : ils
demandent un accès réseau et ffmpeg.

## Structure

```
src/youtubemp3/
├── config.py           # Valeurs par défaut : débits, dossier, modèles de noms de fichier
├── core/               # Métier pur, sans I/O
│   ├── urls.py         # Analyse des liens YouTube, découpe d'un bloc de liens
│   ├── options.py      # Demande de conversion → options yt-dlp
│   ├── progress.py     # Notifications yt-dlp → avancement affichable
│   └── queue.py        # Setlist : file d'attente, états, textes affichés
├── io/                 # Accès externes
│   ├── dependencies.py # Localisation de ffmpeg et du moteur JavaScript
│   ├── downloader.py   # Exécution de la conversion
│   ├── metadata.py     # Lecture du titre et de la durée d'un lien
│   └── updater.py      # Mise à jour de yt-dlp
├── gui/
│   ├── assets/         # Polices Barlow (OFL), icônes, chevron
│   ├── theme.py        # Palette, polices, icônes, feuille de style Qt
│   ├── setlist.py      # Modèle et dessin de la setlist
│   ├── widgets.py      # Interrupteur, champ de liens, feuille scotchée
│   ├── log_panel.py    # Journal en direct, replié ou déplié
│   ├── log_bridge.py   # Relais du module logging vers l'interface
│   ├── main_window.py  # Fenêtre principale
│   └── workers.py      # Fils d'exécution (conversion, titres, mise à jour)
└── app.py              # Démarrage : journal, thème, préférences, fenêtre
tests/                  # Miroir de src/youtubemp3/
```

La direction visuelle (« la setlist de scène ») est décrite dans `DESIGN.md` ; le contexte produit
dans `PRODUCT.md`.
