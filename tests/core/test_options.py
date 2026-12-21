"""Tests de la construction des options yt-dlp."""

from pathlib import Path
from typing import Any

import pytest

from youtubemp3.config import PLAYLIST_TRACK_TEMPLATE, SINGLE_TRACK_TEMPLATE
from youtubemp3.core.options import ConversionRequest, build_ydl_options
from youtubemp3.core.urls import YoutubeLink

OUTPUT_DIRECTORY = Path("C:/Musique")
JS_RUNTIMES = {"node": {"path": None}}


def ignore_progress(payload: dict[str, Any]) -> None:
    """Rappel de progression factice, sans effet.

    Args:
        payload: Notification ignorée.
    """


def ignore_finished_file(file_path: str) -> None:
    """Rappel de fin de piste factice, sans effet.

    Args:
        file_path: Chemin ignoré.
    """


def make_request(
    link: YoutubeLink,
    include_playlist: bool = False,
    bitrate_kbps: int = 192,
) -> ConversionRequest:
    """Construit une demande de conversion avec des valeurs par défaut.

    Args:
        link: Lien à convertir.
        include_playlist: Si la playlist entière est demandée.
        bitrate_kbps: Débit MP3.

    Returns:
        Demande de conversion vers `OUTPUT_DIRECTORY`.
    """
    return ConversionRequest(
        link=link,
        output_directory=OUTPUT_DIRECTORY,
        bitrate_kbps=bitrate_kbps,
        include_playlist=include_playlist,
    )


def build(request: ConversionRequest) -> dict[str, Any]:
    """Construit les options yt-dlp d'une demande avec des dépendances factices.

    Args:
        request: Demande de conversion.

    Returns:
        Options yt-dlp.
    """
    return build_ydl_options(
        request,
        ffmpeg_location=Path("C:/ffmpeg/bin/ffmpeg.exe"),
        js_runtimes=JS_RUNTIMES,
        progress_hook=ignore_progress,
        post_hook=ignore_finished_file,
    )


def find_postprocessor(options: dict[str, Any], key: str) -> dict[str, Any]:
    """Retrouve un post-traitement par sa clé.

    Args:
        options: Options yt-dlp.
        key: Clé du post-traitement, par exemple `FFmpegExtractAudio`.

    Returns:
        La configuration du post-traitement.

    Raises:
        LookupError: Si aucun post-traitement ne porte cette clé.
    """
    for postprocessor in options["postprocessors"]:
        if postprocessor["key"] == key:
            return postprocessor
    raise LookupError(key)


def test_build_ydl_options_extracts_mp3_at_requested_bitrate() -> None:
    """Vérifie que l'audio est converti en MP3 au débit demandé."""
    options = build(make_request(YoutubeLink("dQw4w9WgXcQ", None), bitrate_kbps=320))

    extract_audio = find_postprocessor(options, "FFmpegExtractAudio")
    assert (extract_audio["preferredcodec"], extract_audio["preferredquality"]) == ("mp3", "320")


def test_build_ydl_options_single_video_ignores_playlist() -> None:
    """Vérifie qu'une vidéo seule est écrite à plat et sans parcourir sa playlist."""
    options = build(make_request(YoutubeLink("dQw4w9WgXcQ", "PL123"), include_playlist=False))

    assert options["noplaylist"] is True
    assert options["outtmpl"]["default"] == SINGLE_TRACK_TEMPLATE
    assert options["ignoreerrors"] is False


def test_build_ydl_options_playlist_uses_subfolder_and_tolerates_errors() -> None:
    """Vérifie qu'une playlist va dans un sous-dossier et survit à une vidéo indisponible."""
    options = build(make_request(YoutubeLink("dQw4w9WgXcQ", "PL123"), include_playlist=True))

    assert options["noplaylist"] is False
    assert options["outtmpl"]["default"] == PLAYLIST_TRACK_TEMPLATE
    assert options["ignoreerrors"] == "only_download"


def test_build_ydl_options_playlist_only_link_targets_playlist() -> None:
    """Vérifie qu'un lien de playlist pur vise la playlist même sans la case cochée."""
    options = build(make_request(YoutubeLink(None, "PL123"), include_playlist=False))

    assert options["noplaylist"] is False


def test_build_ydl_options_embeds_metadata_and_thumbnail() -> None:
    """Vérifie que les métadonnées et la pochette sont intégrées au MP3."""
    options = build(make_request(YoutubeLink("dQw4w9WgXcQ", None)))

    keys = [postprocessor["key"] for postprocessor in options["postprocessors"]]
    assert {"FFmpegMetadata", "EmbedThumbnail"} <= set(keys)
    assert options["writethumbnail"] is True


def test_build_ydl_options_writes_to_output_directory() -> None:
    """Vérifie que les fichiers sont écrits dans le dossier demandé."""
    options = build(make_request(YoutubeLink("dQw4w9WgXcQ", None)))

    assert options["paths"]["home"] == str(OUTPUT_DIRECTORY)


@pytest.mark.parametrize("bitrate_kbps", [0, 64, 193, 500])
def test_build_ydl_options_rejects_unsupported_bitrate(bitrate_kbps: int) -> None:
    """Vérifie qu'un débit hors de la liste proposée est refusé."""
    with pytest.raises(ValueError, match="Débit non pris en charge"):
        build(make_request(YoutubeLink("dQw4w9WgXcQ", None), bitrate_kbps=bitrate_kbps))
