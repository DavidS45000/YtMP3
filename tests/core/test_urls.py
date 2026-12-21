"""Tests de l'analyse des liens YouTube."""

import pytest

from youtubemp3.core.urls import (
    InvalidYoutubeUrlError,
    YoutubeLink,
    parse_youtube_url,
    split_youtube_links,
)

VIDEO_ID = "dQw4w9WgXcQ"
PLAYLIST_ID = "PLFgquLnL59alCl_2TQvOiD5Vgm1hCaGSI"


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={VIDEO_ID}",
        f"https://youtube.com/watch?v={VIDEO_ID}&t=42s",
        f"https://m.youtube.com/watch?v={VIDEO_ID}",
        f"https://music.youtube.com/watch?v={VIDEO_ID}&si=abc",
        f"https://youtu.be/{VIDEO_ID}",
        f"https://youtu.be/{VIDEO_ID}?si=tracking",
        f"https://www.youtube.com/shorts/{VIDEO_ID}",
        f"https://www.youtube.com/live/{VIDEO_ID}",
        f"https://www.youtube.com/embed/{VIDEO_ID}",
        f"www.youtube.com/watch?v={VIDEO_ID}",
        f"  https://youtu.be/{VIDEO_ID}  ",
    ],
)
def test_parse_youtube_url_extracts_video_id_from_supported_forms(url: str) -> None:
    """Vérifie que chaque forme de lien vidéo reconnue donne l'identifiant attendu."""
    link = parse_youtube_url(url)

    assert link == YoutubeLink(video_id=VIDEO_ID, playlist_id=None)


def test_parse_youtube_url_keeps_video_and_playlist() -> None:
    """Vérifie qu'un lien vidéo issu d'une playlist conserve les deux identifiants."""
    link = parse_youtube_url(f"https://www.youtube.com/watch?v={VIDEO_ID}&list={PLAYLIST_ID}")

    assert link == YoutubeLink(video_id=VIDEO_ID, playlist_id=PLAYLIST_ID)


def test_parse_youtube_url_accepts_playlist_only_link() -> None:
    """Vérifie qu'un lien de playlist pur est accepté sans vidéo."""
    link = parse_youtube_url(f"https://www.youtube.com/playlist?list={PLAYLIST_ID}")

    assert link == YoutubeLink(video_id=None, playlist_id=PLAYLIST_ID)


@pytest.mark.parametrize(
    ("text", "expected_message"),
    [
        ("", "Aucun lien"),
        ("   ", "Aucun lien"),
        ("https://vimeo.com/123456", "n'est pas YouTube"),
        ("https://www.youtube.com/", "ni une vidéo ni une playlist"),
        ("https://www.youtube.com/@channel", "ni une vidéo ni une playlist"),
        ("https://www.youtube.com/watch?v=trop-court", "Identifiant de vidéo invalide"),
        ("https://youtu.be/", "ni une vidéo ni une playlist"),
        ("https://www.youtube.com/playlist?list=a!b", "Identifiant de playlist invalide"),
        ("du texte quelconque", "n'est pas YouTube"),
    ],
)
def test_parse_youtube_url_rejects_invalid_text(text: str, expected_message: str) -> None:
    """Vérifie que les textes qui ne désignent pas un contenu YouTube sont refusés."""
    with pytest.raises(InvalidYoutubeUrlError, match=expected_message):
        parse_youtube_url(text)


def test_split_youtube_links_extracts_every_link_once() -> None:
    """Vérifie l'extraction d'un bloc multi-lignes, doublons retirés, ordre conservé."""
    text = (
        f"https://youtu.be/{VIDEO_ID}\n"
        "  https://www.youtube.com/watch?v=jNQXAC9IVRw ,"
        f"https://www.youtube.com/watch?v={VIDEO_ID}&t=3s;"
        f"https://www.youtube.com/playlist?list={PLAYLIST_ID}"
    )

    batch = split_youtube_links(text)

    assert batch.links == [
        YoutubeLink(VIDEO_ID, None),
        YoutubeLink("jNQXAC9IVRw", None),
        YoutubeLink(None, PLAYLIST_ID),
    ]
    assert batch.rejected == []


def test_split_youtube_links_reports_unusable_links_and_ignores_words() -> None:
    """Vérifie que les liens inexploitables sont signalés et les simples mots ignorés."""
    batch = split_youtube_links("mes morceaux : https://vimeo.com/42 et youtu.be/court")

    assert batch.links == []
    assert batch.rejected == ["https://vimeo.com/42", "youtu.be/court"]


def test_split_youtube_links_handles_empty_text() -> None:
    """Vérifie qu'un texte vide ne donne rien."""
    batch = split_youtube_links("   ")

    assert (batch.links, batch.rejected) == ([], [])


@pytest.mark.parametrize(
    ("link", "include_playlist", "expected_url"),
    [
        (
            YoutubeLink(VIDEO_ID, None),
            True,
            f"https://www.youtube.com/watch?v={VIDEO_ID}",
        ),
        (
            YoutubeLink(VIDEO_ID, PLAYLIST_ID),
            False,
            f"https://www.youtube.com/watch?v={VIDEO_ID}",
        ),
        (
            YoutubeLink(VIDEO_ID, PLAYLIST_ID),
            True,
            f"https://www.youtube.com/playlist?list={PLAYLIST_ID}",
        ),
        (
            YoutubeLink(None, PLAYLIST_ID),
            False,
            f"https://www.youtube.com/playlist?list={PLAYLIST_ID}",
        ),
    ],
)
def test_build_download_url_targets_video_or_playlist(
    link: YoutubeLink,
    include_playlist: bool,
    expected_url: str,
) -> None:
    """Vérifie que l'URL transmise à yt-dlp vise la vidéo ou la playlist selon le choix."""
    assert link.build_download_url(include_playlist) == expected_url
