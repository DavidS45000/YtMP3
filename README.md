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
uv venv --python 3.13 --seed .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
```

`--seed` installe pip dans l'environnement : le bouton « Mettre à jour yt-dlp » en a besoin.

## Lancement

```powershell
.venv\Scripts\youtubemp3.exe
```

L'exécutable est sans console. Un raccourci Windows peut pointer directement dessus.

Utilisation : copier un lien YouTube, ouvrir l'application (le lien du presse-papiers est repris
automatiquement), puis cliquer sur « Convertir en MP3 ». Pour un lien de vidéo issue d'une
playlist, cocher « Convertir toute la playlist » pour tout récupérer : les pistes vont alors dans un
sous-dossier au nom de la playlist, numérotées.

Le dossier de sortie (par défaut `~/Music/YouTube MP3`) et le débit (par défaut 192 kbit/s) sont
mémorisés d'une session à l'autre.

Un MP3 déjà présent n'est ni retéléchargé ni réécrit : relancer une playlist ne récupère que les
pistes manquantes.

## Maintenance

YouTube modifie régulièrement son site, ce qui casse yt-dlp jusqu'à sa prochaine version. Symptôme :
des vidéos qui se convertissaient échouent toutes. Remède : bouton « Mettre à jour yt-dlp », puis
relancer l'application. Équivalent en ligne de commande :

```powershell
uv pip install --python .venv\Scripts\python.exe --upgrade "yt-dlp[default]"
```

Journal de l'application, à consulter en cas d'échec :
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
│   ├── urls.py         # Analyse et normalisation des liens YouTube
│   ├── options.py      # Demande de conversion → options yt-dlp
│   └── progress.py     # Notifications yt-dlp → avancement affichable
├── io/                 # Accès externes
│   ├── dependencies.py # Localisation de ffmpeg et du moteur JavaScript
│   ├── downloader.py   # Exécution de la conversion
│   └── updater.py      # Mise à jour de yt-dlp
├── gui/
│   ├── main_window.py  # Fenêtre principale
│   └── workers.py      # Fils d'exécution (conversion, mise à jour)
└── app.py              # Démarrage : journal, préférences, fenêtre
tests/                  # Miroir de src/youtubemp3/
```
