"""Exécution d'une conversion YouTube vers MP3 avec yt-dlp."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yt_dlp
from yt_dlp.utils import DownloadCancelled, DownloadError

from youtubemp3.core.options import ConversionRequest, build_ydl_options
from youtubemp3.core.progress import ProgressUpdate, parse_download_progress
from youtubemp3.io.dependencies import find_ffmpeg, find_js_runtimes

logger = logging.getLogger(__name__)


class ConversionError(RuntimeError):
    """Levée quand yt-dlp ou ffmpeg échoue à produire le MP3."""


class ConversionCancelledError(RuntimeError):
    """Levée quand l'utilisateur interrompt la conversion en cours."""


class _YtDlpLogger:
    """Redirige les messages de yt-dlp vers le module `logging`.

    Attributes:
        error_messages: Messages d'erreur reçus, conservés pour le bilan d'une playlist.
    """

    def __init__(self) -> None:
        """Initialise un journal sans erreur enregistrée."""
        self.error_messages: list[str] = []

    def debug(self, message: str) -> None:
        """Journalise un message de diagnostic de yt-dlp.

        Args:
            message: Message transmis par yt-dlp.
        """
        logger.debug(message)

    def info(self, message: str) -> None:
        """Journalise un message d'information de yt-dlp.

        Args:
            message: Message transmis par yt-dlp.
        """
        logger.info(message)

    def warning(self, message: str) -> None:
        """Journalise un avertissement de yt-dlp.

        Args:
            message: Message transmis par yt-dlp.
        """
        logger.warning(message)

    def error(self, message: str) -> None:
        """Journalise et conserve une erreur de yt-dlp.

        Args:
            message: Message transmis par yt-dlp.
        """
        logger.error(message)
        self.error_messages.append(message)


def convert_to_mp3(
    request: ConversionRequest,
    on_progress: Callable[[ProgressUpdate], None],
    is_cancel_requested: Callable[[], bool],
) -> list[Path]:
    """Télécharge l'audio désigné par la demande et le convertit en MP3.

    Bloquant : à appeler hors du fil de l'interface. Les MP3 déjà présents sont conservés
    tels quels et comptés dans le résultat.

    Args:
        request: Demande de conversion.
        on_progress: Fonction appelée à chaque étape d'avancement.
        is_cancel_requested: Fonction consultée pendant le téléchargement ; si elle renvoie
            `True`, la conversion s'arrête.

    Returns:
        Chemins des MP3 produits, dans l'ordre de traitement.

    Raises:
        MissingDependencyError: Si ffmpeg est introuvable.
        ConversionCancelledError: Si l'utilisateur a interrompu la conversion.
        ConversionError: Si aucune piste n'a pu être convertie.
    """
    produced_files: list[Path] = []
    ytdlp_logger = _YtDlpLogger()

    def handle_progress(payload: dict[str, Any]) -> None:
        """Relaie la progression de yt-dlp et applique une éventuelle annulation.

        Args:
            payload: Notification de progression de yt-dlp.

        Raises:
            DownloadCancelled: Si l'utilisateur a demandé l'arrêt ; yt-dlp interrompt alors
                le téléchargement en cours.
        """
        if is_cancel_requested():
            raise DownloadCancelled("Conversion annulée par l'utilisateur.")
        update = parse_download_progress(payload)
        if update is not None:
            on_progress(update)

    def handle_finished_file(file_path: str) -> None:
        """Enregistre un MP3 terminé.

        Args:
            file_path: Chemin du fichier final, transmis par yt-dlp.
        """
        produced_files.append(Path(file_path))
        logger.info("MP3 prêt : %s", file_path)

    options = build_ydl_options(
        request,
        ffmpeg_location=find_ffmpeg(),
        js_runtimes=find_js_runtimes(),
        progress_hook=handle_progress,
        post_hook=handle_finished_file,
    )
    options["logger"] = ytdlp_logger
    download_url = request.link.build_download_url(request.include_playlist)
    logger.info("Conversion de %s vers %s", download_url, request.output_directory)

    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            downloader.download([download_url])
    except DownloadCancelled as error:
        raise ConversionCancelledError(str(error)) from error
    except DownloadError as error:
        raise ConversionError(_clean_ytdlp_message(str(error))) from error

    if not produced_files:
        details = ytdlp_logger.error_messages[-1] if ytdlp_logger.error_messages else ""
        raise ConversionError(
            f"Aucune piste n'a pu être convertie. {_clean_ytdlp_message(details)}".strip()
        )
    return produced_files


def _clean_ytdlp_message(message: str) -> str:
    """Retire le préfixe technique `ERROR:` des messages de yt-dlp.

    Args:
        message: Message brut de yt-dlp.

    Returns:
        Le message sans préfixe ni espaces superflus.

    Example:
        >>> _clean_ytdlp_message("ERROR: [youtube] abc: Video unavailable")
        '[youtube] abc: Video unavailable'
    """
    return message.removeprefix("ERROR:").strip()
