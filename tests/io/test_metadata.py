"""Tests de la lecture des titres."""

from pathlib import Path

import pytest

from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.urls import parse_youtube_url
from youtubemp3.io.metadata import LinkMetadata, MetadataError, describe_info, fetch_link_metadata


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        ({"title": "Teardrop", "duration": 329}, LinkMetadata("Teardrop", "5:29")),
        ({"title": "Direct", "duration": None}, LinkMetadata("Direct", None)),
        ({}, LinkMetadata("Titre inconnu", None)),
        (
            {"_type": "playlist", "title": "Album", "playlist_count": 17},
            LinkMetadata("Album", "Playlist · 17 titres"),
        ),
        (
            {"_type": "playlist", "title": "Single", "entries": [{}]},
            LinkMetadata("Single", "Playlist · 1 titre"),
        ),
        (
            {"_type": "playlist", "title": "Mix", "entries": iter([])},
            LinkMetadata("Mix", "Playlist"),
        ),
    ],
)
def test_describe_info_reduces_ytdlp_answer(info: dict, expected: LinkMetadata) -> None:
    """Vérifie le titre et l'information secondaire tirés de la réponse de yt-dlp."""
    assert describe_info(info) == expected


def make_request(url: str) -> ConversionRequest:
    """Construit une demande de conversion de vidéo seule.

    Args:
        url: Lien YouTube.

    Returns:
        Demande vers un dossier fictif.
    """
    return ConversionRequest(parse_youtube_url(url), Path("C:/Musique"), 192, False)


@pytest.mark.integration
@pytest.mark.slow
def test_fetch_link_metadata_reads_real_title() -> None:
    """Vérifie la lecture du titre et de la durée d'une vraie vidéo."""
    metadata = fetch_link_metadata(make_request("https://youtu.be/jNQXAC9IVRw"))

    assert metadata == LinkMetadata("Me at the zoo", "0:19")


@pytest.mark.integration
@pytest.mark.slow
def test_fetch_link_metadata_raises_for_unavailable_video() -> None:
    """Vérifie l'erreur sur une vidéo inexistante."""
    with pytest.raises(MetadataError):
        fetch_link_metadata(make_request("https://youtu.be/xxxxxxxxxxx"))
