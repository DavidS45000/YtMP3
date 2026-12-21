"""Mise à jour de yt-dlp, que les évolutions de YouTube rendent régulièrement nécessaire."""

import logging
import subprocess
import sys
from importlib import metadata

logger = logging.getLogger(__name__)

UPDATE_TIMEOUT_SECONDS = 300


class UpdateError(RuntimeError):
    """Levée quand la mise à jour de yt-dlp échoue."""


def installed_ytdlp_version() -> str:
    """Donne la version de yt-dlp installée dans l'environnement courant.

    Returns:
        Numéro de version, par exemple `2026.12.12`.
    """
    return metadata.version("yt-dlp")


def update_ytdlp() -> str:
    """Met à jour yt-dlp et ses composants YouTube dans l'environnement courant.

    La nouvelle version n'est chargée qu'au prochain lancement de l'application.

    Returns:
        Version installée après la mise à jour, lue depuis les métadonnées du paquet.

    Raises:
        UpdateError: Si pip échoue ou dépasse `UPDATE_TIMEOUT_SECONDS`.
    """
    command = [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp[default]"]
    logger.info("Mise à jour : %s", " ".join(command))
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=UPDATE_TIMEOUT_SECONDS,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired as error:
        raise UpdateError("La mise à jour a dépassé le délai imparti.") from error

    if completed.returncode != 0:
        logger.error("Échec de pip :\n%s", completed.stderr)
        last_line = completed.stderr.strip().splitlines()[-1:] or ["erreur inconnue"]
        raise UpdateError(f"pip a échoué : {last_line[0]}")

    return installed_ytdlp_version()
