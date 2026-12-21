"""Tests de l'interprétation de la progression yt-dlp."""

from pathlib import Path

import pytest

from youtubemp3.core.progress import (
    ProgressUpdate,
    describe_progress,
    describe_result,
    format_speed,
    overall_fraction,
    parse_download_progress,
)


def test_parse_download_progress_computes_fraction_from_total_bytes() -> None:
    """Vérifie le calcul de la part téléchargée à partir de la taille exacte."""
    payload = {
        "status": "downloading",
        "downloaded_bytes": 250,
        "total_bytes": 1000,
        "info_dict": {"title": "Titre"},
    }

    update = parse_download_progress(payload)

    assert update == ProgressUpdate("downloading", "Titre", 0.25, None, None)


def test_parse_download_progress_falls_back_to_estimated_size() -> None:
    """Vérifie que l'estimation de taille sert quand la taille exacte manque."""
    payload = {"status": "downloading", "downloaded_bytes": 50, "total_bytes_estimate": 100}

    update = parse_download_progress(payload)

    assert update is not None and update.fraction == 0.5


def test_parse_download_progress_unknown_size_gives_no_fraction() -> None:
    """Vérifie qu'une taille inconnue donne un avancement indéterminé."""
    payload = {"status": "downloading", "downloaded_bytes": 50, "filename": "piste.webm"}

    update = parse_download_progress(payload)

    assert update is not None and update.fraction is None and update.title == "piste.webm"


def test_parse_download_progress_clamps_fraction_to_one() -> None:
    """Vérifie qu'une estimation de taille trop basse ne dépasse pas 100 %."""
    payload = {"status": "downloading", "downloaded_bytes": 150, "total_bytes_estimate": 100}

    update = parse_download_progress(payload)

    assert update is not None and update.fraction == 1.0


def test_parse_download_progress_finished_switches_to_conversion() -> None:
    """Vérifie que la fin du téléchargement annonce la conversion, avec le rang en playlist."""
    payload = {
        "status": "finished",
        "info_dict": {"title": "Titre", "playlist_index": 3, "n_entries": 10},
    }

    update = parse_download_progress(payload)

    assert update == ProgressUpdate("converting", "Titre", 1.0, 3, 10)


@pytest.mark.parametrize("status", ["error", "inconnu", None])
def test_parse_download_progress_ignores_other_statuses(status: str | None) -> None:
    """Vérifie que les statuts sans intérêt pour l'affichage sont ignorés."""
    assert parse_download_progress({"status": status}) is None


@pytest.mark.parametrize(
    ("update", "expected_fraction"),
    [
        (ProgressUpdate("downloading", "t", 0.4, None, None), 0.4),
        (ProgressUpdate("downloading", "t", None, None, None), None),
        (ProgressUpdate("converting", "t", 1.0, None, None), None),
        (ProgressUpdate("downloading", "t", 0.5, 1, 2), 0.25),
        (ProgressUpdate("downloading", "t", None, 2, 4), 0.25),
        (ProgressUpdate("converting", "t", 1.0, 4, 4), 1.0),
    ],
)
def test_overall_fraction_covers_single_and_playlist(
    update: ProgressUpdate,
    expected_fraction: float | None,
) -> None:
    """Vérifie l'avancement global, par piste hors playlist et sur l'ensemble en playlist."""
    assert overall_fraction(update) == expected_fraction


@pytest.mark.parametrize(
    ("update", "expected_text"),
    [
        (ProgressUpdate("downloading", "Titre", 0.42, None, None), "Téléchargement : Titre (42 %)"),
        (ProgressUpdate("downloading", "Titre", None, None, None), "Téléchargement : Titre"),
        (ProgressUpdate("converting", "Titre", 1.0, 2, 5), "[2/5] Conversion en MP3 : Titre"),
    ],
)
def test_describe_progress_formats_status_line(update: ProgressUpdate, expected_text: str) -> None:
    """Vérifie la ligne d'état affichée pour chaque phase."""
    assert describe_progress(update) == expected_text


def test_parse_download_progress_keeps_speed_while_downloading() -> None:
    """Vérifie que le débit est conservé pendant le téléchargement."""
    payload = {"status": "downloading", "downloaded_bytes": 1, "total_bytes": 2, "speed": 2048.0}

    update = parse_download_progress(payload)

    assert update is not None and update.speed_bytes_per_second == 2048.0


def test_describe_progress_includes_speed_when_known() -> None:
    """Vérifie que le débit s'ajoute au pourcentage dans la ligne d'état."""
    update = ProgressUpdate("downloading", "Titre", 0.5, None, None, 3_250_000)

    assert describe_progress(update) == "Téléchargement : Titre (50 %, 3,1 Mo/s)"


@pytest.mark.parametrize(
    ("bytes_per_second", "expected_text"),
    [(512_000, "500 ko/s"), (1_048_576, "1,0 Mo/s"), (3_250_000, "3,1 Mo/s")],
)
def test_format_speed_switches_unit_at_one_megabyte(
    bytes_per_second: float,
    expected_text: str,
) -> None:
    """Vérifie le passage de ko/s à Mo/s et la virgule décimale."""
    assert format_speed(bytes_per_second) == expected_text


@pytest.mark.parametrize(
    ("produced_files", "expected_text"),
    [
        ([Path("C:/Musique/Titre.mp3")], "Terminé : Titre.mp3"),
        ([Path("a.mp3"), Path("b.mp3"), Path("c.mp3")], "Terminé : 3 MP3 prêts."),
    ],
)
def test_describe_result_names_single_file_or_counts(
    produced_files: list[Path],
    expected_text: str,
) -> None:
    """Vérifie le résumé d'une conversion, au singulier comme au pluriel."""
    assert describe_result(produced_files) == expected_text
