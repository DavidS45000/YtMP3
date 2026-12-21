"""Valeurs par défaut de l'application.

Les préférences de l'utilisateur (dossier de sortie, débit) sont persistées par l'interface ;
ce module ne fixe que leurs valeurs initiales et les bornes admises.
"""

from pathlib import Path

APPLICATION_NAME = "YouTube MP3"
ORGANIZATION_NAME = "youtubemp3"

AUDIO_BITRATES_KBPS: tuple[int, ...] = (128, 192, 256, 320)
# Maximum du format MP3 : la source YouTube (Opus ou AAC) est réencodée avec le moins de perte.
DEFAULT_BITRATE_KBPS = 320

DEFAULT_OUTPUT_DIRECTORY = Path.home() / "Music" / "YouTube MP3"

SINGLE_TRACK_TEMPLATE = "%(title)s.%(ext)s"
PLAYLIST_TRACK_TEMPLATE = "%(playlist_title)s/%(playlist_index)03d - %(title)s.%(ext)s"
