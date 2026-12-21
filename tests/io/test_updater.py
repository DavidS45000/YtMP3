"""Tests de la mise à jour de yt-dlp, sans lancer réellement pip."""

import subprocess
from typing import Any, NoReturn

import pytest

from youtubemp3.io import updater
from youtubemp3.io.updater import UpdateError, installed_ytdlp_version, update_ytdlp


def fake_run_factory(returncode: int, stderr: str = "") -> Any:
    """Fabrique un substitut de `subprocess.run` au résultat imposé.

    Args:
        returncode: Code de sortie simulé.
        stderr: Sortie d'erreur simulée.

    Returns:
        Fonction de même signature que `subprocess.run`.
    """

    def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        """Renvoie le résultat imposé sans rien exécuter.

        Args:
            command: Commande ignorée.
            **kwargs: Options ignorées.

        Returns:
            Résultat de processus simulé.
        """
        return subprocess.CompletedProcess(command, returncode, stdout="", stderr=stderr)

    return fake_run


def test_installed_ytdlp_version_is_a_date_version() -> None:
    """Vérifie que la version installée suit le format daté de yt-dlp."""
    assert installed_ytdlp_version().count(".") >= 2


def test_update_ytdlp_returns_installed_version(monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie qu'une mise à jour réussie renvoie la version installée."""
    monkeypatch.setattr(updater.subprocess, "run", fake_run_factory(returncode=0))

    assert update_ytdlp() == installed_ytdlp_version()


def test_update_ytdlp_raises_on_pip_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie que l'échec de pip remonte avec sa dernière ligne d'erreur."""
    monkeypatch.setattr(
        updater.subprocess,
        "run",
        fake_run_factory(returncode=1, stderr="Collecting\nERROR: réseau indisponible"),
    )

    with pytest.raises(UpdateError, match="réseau indisponible"):
        update_ytdlp()


def hanging_run(command: list[str], **kwargs: Any) -> NoReturn:
    """Simule un pip qui dépasse le délai.

    Args:
        command: Commande ignorée.
        **kwargs: Options ignorées.

    Returns:
        Ne renvoie jamais : la fonction lève toujours.

    Raises:
        subprocess.TimeoutExpired: Toujours.
    """
    raise subprocess.TimeoutExpired(command, timeout=1)


def test_update_ytdlp_raises_on_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie qu'un pip bloqué est interrompu avec une erreur explicite."""
    monkeypatch.setattr(updater.subprocess, "run", hanging_run)

    with pytest.raises(UpdateError, match="délai"):
        update_ytdlp()
