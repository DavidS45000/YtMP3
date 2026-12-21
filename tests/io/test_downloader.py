"""Tests d'intégration de la conversion : réseau, YouTube et ffmpeg réels.

Exclus d'une exécution rapide par `pytest -m "not integration"`.
"""

from pathlib import Path

import pytest
from mutagen.easyid3 import EasyID3
from mutagen.mp3 import MP3

from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import ProgressUpdate
from youtubemp3.core.urls import parse_youtube_url
from youtubemp3.io.downloader import ConversionCancelledError, ConversionError, convert_to_mp3

# Première vidéo publiée sur YouTube : 19 secondes, en ligne depuis 2005.
SHORT_VIDEO_URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
UNAVAILABLE_VIDEO_URL = "https://www.youtube.com/watch?v=xxxxxxxxxxx"

pytestmark = [pytest.mark.integration, pytest.mark.slow]


def make_request(url: str, output_directory: Path) -> ConversionRequest:
    """Construit une demande de conversion en 128 kbit/s, la plus rapide.

    Args:
        url: Lien YouTube.
        output_directory: Dossier de sortie.

    Returns:
        Demande de conversion d'une vidéo seule.
    """
    return ConversionRequest(
        link=parse_youtube_url(url),
        output_directory=output_directory,
        bitrate_kbps=128,
        include_playlist=False,
    )


def never_cancel() -> bool:
    """Indique qu'aucune annulation n'est demandée.

    Returns:
        Toujours `False`.
    """
    return False


def test_convert_to_mp3_produces_tagged_mp3(tmp_path: Path) -> None:
    """Vérifie qu'une vraie vidéo devient un MP3 au bon débit, titré et avec pochette."""
    updates: list[ProgressUpdate] = []

    produced_files = convert_to_mp3(
        make_request(SHORT_VIDEO_URL, tmp_path), updates.append, never_cancel
    )

    assert len(produced_files) == 1
    mp3_file = produced_files[0]
    assert mp3_file.suffix == ".mp3" and mp3_file.parent == tmp_path
    audio = MP3(mp3_file)
    assert audio.info.length == pytest.approx(19, abs=2)
    assert audio.info.bitrate == 128_000
    assert EasyID3(mp3_file)["title"] == ["Me at the zoo"]
    assert any(frame.startswith("APIC") for frame in audio.tags)
    assert any(update.phase == "converting" for update in updates)
    assert list(tmp_path.iterdir()) == [mp3_file]


def test_convert_to_mp3_is_idempotent(tmp_path: Path) -> None:
    """Vérifie qu'une seconde conversion réutilise le MP3 existant sans le réécrire."""
    request = make_request(SHORT_VIDEO_URL, tmp_path)
    first_file = convert_to_mp3(request, lambda update: None, never_cancel)[0]
    first_modification_time = first_file.stat().st_mtime_ns

    second_file = convert_to_mp3(request, lambda update: None, never_cancel)[0]

    assert second_file == first_file
    assert second_file.stat().st_mtime_ns == first_modification_time


def test_convert_to_mp3_stops_when_cancelled(tmp_path: Path) -> None:
    """Vérifie que l'annulation interrompt la conversion sans produire de MP3."""
    with pytest.raises(ConversionCancelledError):
        convert_to_mp3(make_request(SHORT_VIDEO_URL, tmp_path), lambda update: None, lambda: True)

    assert not list(tmp_path.glob("*.mp3"))


def test_convert_to_mp3_raises_for_unavailable_video(tmp_path: Path) -> None:
    """Vérifie qu'une vidéo inexistante donne une erreur de conversion lisible."""
    with pytest.raises(ConversionError, match="youtube"):
        convert_to_mp3(
            make_request(UNAVAILABLE_VIDEO_URL, tmp_path), lambda update: None, never_cancel
        )
