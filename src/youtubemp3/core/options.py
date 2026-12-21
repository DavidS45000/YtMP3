"""Traduction d'une demande de conversion en options yt-dlp."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from youtubemp3.config import (
    AUDIO_BITRATES_KBPS,
    PLAYLIST_TRACK_TEMPLATE,
    SINGLE_TRACK_TEMPLATE,
)
from youtubemp3.core.urls import YoutubeLink


@dataclass(frozen=True, slots=True)
class ConversionRequest:
    """Ce que l'utilisateur demande : quoi convertir, où, et à quelle qualité.

    Attributes:
        link: Lien YouTube analysé.
        output_directory: Dossier où écrire les MP3. Créé par yt-dlp s'il n'existe pas.
        bitrate_kbps: Débit MP3 cible, parmi `AUDIO_BITRATES_KBPS`.
        include_playlist: Si `True`, convertit toute la playlist mentionnée par le lien.
    """

    link: YoutubeLink
    output_directory: Path
    bitrate_kbps: int
    include_playlist: bool

    @property
    def targets_playlist(self) -> bool:
        """Indique si la conversion porte sur une playlist entière.

        Returns:
            `True` si la playlist est demandée, ou si le lien ne désigne qu'une playlist.
        """
        return self.link.has_playlist and (self.include_playlist or self.link.video_id is None)


def build_ydl_options(
    request: ConversionRequest,
    ffmpeg_location: Path,
    js_runtimes: dict[str, dict[str, str | None]],
    progress_hook: Callable[[dict[str, Any]], None],
    post_hook: Callable[[str], None],
) -> dict[str, Any]:
    """Construit le dictionnaire d'options de `yt_dlp.YoutubeDL` pour une conversion MP3.

    L'audio de meilleure qualité est téléchargé puis converti en MP3 par ffmpeg. Les
    métadonnées (titre, artiste, chapitres) et la miniature sont intégrées au fichier. Un MP3
    déjà présent n'est ni retéléchargé ni réécrit, ce qui rend la conversion rejouable.

    Args:
        request: Demande de conversion.
        ffmpeg_location: Chemin de l'exécutable ffmpeg, ou du dossier qui le contient.
        js_runtimes: Moteurs JavaScript utilisables par yt-dlp pour YouTube, au format de
            l'option `js_runtimes` (par exemple `{"node": {"path": None}}`).
        progress_hook: Fonction appelée par yt-dlp pendant le téléchargement.
        post_hook: Fonction appelée avec le chemin du fichier final de chaque piste.

    Returns:
        Options prêtes à passer à `yt_dlp.YoutubeDL`.

    Raises:
        ValueError: Si le débit n'est pas l'un de `AUDIO_BITRATES_KBPS`.
    """
    if request.bitrate_kbps not in AUDIO_BITRATES_KBPS:
        raise ValueError(
            f"Débit non pris en charge : {request.bitrate_kbps} kbit/s "
            f"(attendu : {', '.join(map(str, AUDIO_BITRATES_KBPS))})."
        )

    targets_playlist = request.targets_playlist
    return {
        "format": "bestaudio/best",
        "paths": {"home": str(request.output_directory)},
        "outtmpl": {
            "default": PLAYLIST_TRACK_TEMPLATE if targets_playlist else SINGLE_TRACK_TEMPLATE,
            "pl_thumbnail": "",
        },
        "windowsfilenames": True,
        "noplaylist": not targets_playlist,
        # Dans une playlist, une vidéo indisponible ne doit pas interrompre les suivantes.
        "ignoreerrors": "only_download" if targets_playlist else False,
        "writethumbnail": True,
        "final_ext": "mp3",
        "ffmpeg_location": str(ffmpeg_location),
        "js_runtimes": js_runtimes,
        "postprocessors": [
            {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"},
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(request.bitrate_kbps),
                "nopostoverwrites": False,
            },
            {
                "key": "FFmpegMetadata",
                "add_chapters": True,
                "add_metadata": True,
                "add_infojson": "if_exists",
            },
            {"key": "EmbedThumbnail", "already_have_thumbnail": False},
        ],
        "progress_hooks": [progress_hook],
        "post_hooks": [post_hook],
        "retries": 10,
        "fragment_retries": 10,
        "quiet": True,
        "no_warnings": False,
        "noprogress": True,
    }
