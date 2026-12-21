"""Tests de la localisation de ffmpeg et des moteurs JavaScript."""

from pathlib import Path

import pytest

from youtubemp3.io.dependencies import MissingDependencyError, find_ffmpeg, find_js_runtimes


def create_fake_executables(directory: Path, names: list[str]) -> None:
    """Crée des exécutables factices reconnus par `shutil.which` sous Windows.

    Args:
        directory: Dossier où les créer.
        names: Noms sans extension, par exemple `ffmpeg`.
    """
    directory.mkdir(parents=True, exist_ok=True)
    for name in names:
        executable = directory / f"{name}.exe"
        executable.write_bytes(b"")
        executable.chmod(0o755)


@pytest.fixture
def empty_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Remplace le `PATH` par un dossier vide.

    Args:
        monkeypatch: Fixture pytest qui restaure le `PATH` après le test.
        tmp_path: Dossier temporaire du test.

    Returns:
        Le dossier vide placé dans le `PATH`.
    """
    empty_directory = tmp_path / "vide"
    empty_directory.mkdir()
    monkeypatch.setenv("PATH", str(empty_directory))
    return empty_directory


def test_find_ffmpeg_uses_extra_directory_when_not_in_path(
    empty_path: Path,
    tmp_path: Path,
) -> None:
    """Vérifie que ffmpeg est trouvé dans un dossier winget absent du `PATH`."""
    winget_links = tmp_path / "Links"
    create_fake_executables(winget_links, ["ffmpeg", "ffprobe"])

    ffmpeg_path = find_ffmpeg([winget_links])

    assert ffmpeg_path.parent == winget_links


def test_find_ffmpeg_rejects_ffmpeg_without_ffprobe(empty_path: Path, tmp_path: Path) -> None:
    """Vérifie qu'un ffmpeg privé de ffprobe est refusé, yt-dlp ayant besoin des deux."""
    incomplete_directory = tmp_path / "incomplet"
    create_fake_executables(incomplete_directory, ["ffmpeg"])

    with pytest.raises(MissingDependencyError, match="winget install"):
        find_ffmpeg([incomplete_directory])


def test_find_ffmpeg_raises_when_absent(empty_path: Path) -> None:
    """Vérifie l'erreur explicite quand ffmpeg n'est nulle part."""
    with pytest.raises(MissingDependencyError, match="ffmpeg est introuvable"):
        find_ffmpeg([])


def test_find_js_runtimes_lists_installed_runtimes(empty_path: Path) -> None:
    """Vérifie que seuls les moteurs JavaScript présents sont retenus."""
    create_fake_executables(empty_path, ["node"])

    runtimes = find_js_runtimes()

    assert list(runtimes) == ["node"]


def test_find_js_runtimes_falls_back_to_default_when_none(empty_path: Path) -> None:
    """Vérifie le repli sur la valeur par défaut de yt-dlp en l'absence de moteur."""
    assert find_js_runtimes() == {"deno": {"path": None}}
