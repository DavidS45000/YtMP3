"""Lecture rapide du titre d'un lien avant sa conversion."""

import logging
from dataclasses import dataclass
from typing import Any

import yt_dlp
from yt_dlp.utils import DownloadError

from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import format_duration
from youtubemp3.io.dependencies import find_js_runtimes

logger = logging.getLogger(__name__)


class MetadataError(RuntimeError):
    """Levée quand YouTube ne livre pas les informations d'un lien."""


@dataclass(frozen=True, slots=True)
class LinkMetadata:
    """Ce qu'on affiche d'un lien avant de le convertir.

    Attributes:
        title: Titre de la vidéo ou de la playlist.
        detail: Durée d'une vidéo (`5:29`) ou taille d'une playlist (`Playlist · 17 titres`).
    """

    title: str
    detail: str | None


def fetch_link_metadata(request: ConversionRequest) -> LinkMetadata:
    """Interroge YouTube pour le titre d'un lien, sans rien télécharger.

    Une playlist est lue à plat : seul son sommaire est récupéré, pas chacune de ses vidéos.

    Args:
        request: Demande de conversion dont on veut le titre.

    Returns:
        Titre et information secondaire.

    Raises:
        MetadataError: Si le lien est indisponible ou que YouTube refuse la requête.
    """
    options: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": not request.targets_playlist,
        "extract_flat": "in_playlist",
        "js_runtimes": find_js_runtimes(),
        "logger": logger,
    }
    url = request.link.build_download_url(request.include_playlist)
    try:
        with yt_dlp.YoutubeDL(options) as client:
            info = client.extract_info(url, download=False, process=False)
    except DownloadError as error:
        raise MetadataError(str(error).removeprefix("ERROR:").strip()) from error
    return describe_info(info or {})


def describe_info(info: dict[str, Any]) -> LinkMetadata:
    """Réduit la réponse de yt-dlp au titre et à l'information secondaire.

    Args:
        info: Dictionnaire renvoyé par `extract_info`. Clés exploitées : `_type`, `title`,
            `duration`, `playlist_count`, `entries`.

    Returns:
        Titre et information secondaire, avec des valeurs de repli si elles manquent.

    Example:
        >>> describe_info({"title": "Teardrop", "duration": 329})
        LinkMetadata(title='Teardrop', detail='5:29')
    """
    title = str(info.get("title") or "Titre inconnu")
    if info.get("_type") == "playlist":
        track_count = info.get("playlist_count")
        entries = info.get("entries")
        if track_count is None and isinstance(entries, list):
            track_count = len(entries)
        if track_count is None:
            return LinkMetadata(title=title, detail="Playlist")
        noun = "titre" if track_count == 1 else "titres"
        return LinkMetadata(title=title, detail=f"Playlist · {track_count} {noun}")
    duration = info.get("duration")
    return LinkMetadata(title=title, detail=format_duration(duration) if duration else None)
