"""Localisation des programmes externes dont dépend la conversion : ffmpeg et un moteur JS."""

import logging
import os
import shutil
from collections.abc import Iterable
from pathlib import Path

logger = logging.getLogger(__name__)

JS_RUNTIME_NAMES: tuple[str, ...] = ("deno", "node", "bun")


class MissingDependencyError(RuntimeError):
    """Levée quand un programme externe indispensable est introuvable."""


def default_ffmpeg_search_directories() -> list[Path]:
    """Liste les dossiers où winget installe ffmpeg, en plus du `PATH`.

    Un programme installé par winget n'apparaît dans le `PATH` qu'après redémarrage de la
    session : on le cherche donc aussi directement dans les dossiers de winget.

    Returns:
        Dossiers candidats, existants ou non, du plus probable au moins probable.
    """
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return []
    winget_root = Path(local_app_data) / "Microsoft" / "WinGet"
    package_bin_directories = sorted(winget_root.glob("Packages/*FFmpeg*/*/bin"))
    return [winget_root / "Links", *package_bin_directories]


def find_ffmpeg(extra_directories: Iterable[Path] | None = None) -> Path:
    """Trouve l'exécutable ffmpeg, accompagné de ffprobe.

    Args:
        extra_directories: Dossiers à fouiller si ffmpeg n'est pas dans le `PATH`. Par défaut,
            ceux de `default_ffmpeg_search_directories`.

    Returns:
        Chemin de l'exécutable ffmpeg.

    Raises:
        MissingDependencyError: Si ffmpeg ou ffprobe est introuvable.
    """
    directories = (
        default_ffmpeg_search_directories() if extra_directories is None else extra_directories
    )
    candidates = [shutil.which("ffmpeg")]
    candidates += [shutil.which("ffmpeg", path=str(directory)) for directory in directories]

    for candidate in candidates:
        if candidate is None:
            continue
        ffmpeg_path = Path(candidate)
        if shutil.which("ffprobe", path=str(ffmpeg_path.parent)) is not None:
            logger.debug("ffmpeg trouvé : %s", ffmpeg_path)
            return ffmpeg_path

    raise MissingDependencyError(
        "ffmpeg est introuvable. Installez-le avec : winget install --id Gyan.FFmpeg -e"
    )


def find_js_runtimes() -> dict[str, dict[str, str | None]]:
    """Recense les moteurs JavaScript installés, nécessaires à yt-dlp pour YouTube.

    Returns:
        Moteurs trouvés, au format de l'option `js_runtimes` de yt-dlp, dans l'ordre de
        préférence de `JS_RUNTIME_NAMES`. Si aucun n'est trouvé, renvoie la valeur par défaut
        de yt-dlp (`deno`) et journalise un avertissement : certaines vidéos échoueront.
    """
    runtimes: dict[str, dict[str, str | None]] = {
        name: {"path": executable}
        for name in JS_RUNTIME_NAMES
        if (executable := shutil.which(name)) is not None
    }
    if not runtimes:
        logger.warning("Aucun moteur JavaScript (deno, node, bun) : YouTube peut refuser l'accès.")
        return {"deno": {"path": None}}
    return runtimes
