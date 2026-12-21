"""Tests de la fenêtre principale, affichée hors écran."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QEventLoop, QSettings, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from youtubemp3.gui.main_window import SETTING_BITRATE, SETTING_OUTPUT_DIRECTORY, MainWindow


@pytest.fixture(scope="module")
def application() -> QApplication:
    """Fournit l'application Qt, unique pour tout le module.

    Returns:
        L'instance `QApplication`, créée si besoin.
    """
    return QApplication.instance() or QApplication([])


@pytest.fixture
def settings(tmp_path: Path) -> QSettings:
    """Fournit des préférences isolées dans un fichier INI temporaire.

    Args:
        tmp_path: Dossier temporaire du test.

    Returns:
        Stockage de préférences vide.
    """
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


@pytest.fixture
def window(application: QApplication, settings: QSettings) -> Iterator[MainWindow]:
    """Fournit une fenêtre principale, presse-papiers vidé au préalable.

    Args:
        application: Application Qt, requise avant toute fenêtre.
        settings: Préférences isolées.

    Yields:
        Fenêtre construite et non affichée.
    """
    QGuiApplication.clipboard().clear()
    main_window = MainWindow(settings)
    yield main_window
    main_window.close()


def test_convert_button_disabled_without_link(window: MainWindow) -> None:
    """Vérifie qu'on ne peut pas lancer une conversion sans lien."""
    assert not window.convert_button.isEnabled()


def test_valid_link_enables_conversion(window: MainWindow) -> None:
    """Vérifie qu'un lien valide active le bouton de conversion."""
    window.url_input.setText("https://youtu.be/jNQXAC9IVRw")

    assert window.convert_button.isEnabled()


def test_invalid_link_shows_reason(window: MainWindow) -> None:
    """Vérifie qu'un lien refusé explique pourquoi et garde le bouton inactif."""
    window.url_input.setText("https://vimeo.com/123")

    assert "n'est pas YouTube" in window.url_feedback_label.text()
    assert not window.convert_button.isEnabled()


@pytest.mark.parametrize(
    ("url", "expected_visible"),
    [
        ("https://www.youtube.com/watch?v=jNQXAC9IVRw", False),
        ("https://www.youtube.com/watch?v=jNQXAC9IVRw&list=PL123", True),
        ("https://www.youtube.com/playlist?list=PL123", False),
    ],
)
def test_playlist_checkbox_only_for_video_inside_playlist(
    window: MainWindow,
    url: str,
    expected_visible: bool,
) -> None:
    """Vérifie que le choix « toute la playlist » n'est proposé que lorsqu'il a un sens."""
    window.url_input.setText(url)

    assert window.playlist_checkbox.isVisibleTo(window) is expected_visible


def test_clipboard_link_prefills_input(application: QApplication, settings: QSettings) -> None:
    """Vérifie qu'un lien YouTube copié est repris à l'ouverture."""
    QGuiApplication.clipboard().setText("https://youtu.be/jNQXAC9IVRw")

    main_window = MainWindow(settings)

    assert main_window.url_input.text() == "https://youtu.be/jNQXAC9IVRw"
    main_window.close()


def test_settings_are_restored(
    application: QApplication,
    settings: QSettings,
    tmp_path: Path,
) -> None:
    """Vérifie que le dossier et le débit de la session précédente sont repris."""
    settings.setValue(SETTING_OUTPUT_DIRECTORY, str(tmp_path / "Musique"))
    settings.setValue(SETTING_BITRATE, 320)

    main_window = MainWindow(settings)

    assert main_window.output_directory_input.text() == str(tmp_path / "Musique")
    assert main_window.bitrate_combo.currentData() == 320
    main_window.close()


@pytest.mark.integration
@pytest.mark.slow
def test_conversion_from_window_lists_produced_file(
    window: MainWindow,
    tmp_path: Path,
) -> None:
    """Vérifie le parcours complet : lien saisi, conversion, MP3 listé et saisie libérée."""
    window._set_output_directory(tmp_path)
    window.url_input.setText("https://youtu.be/jNQXAC9IVRw")
    event_loop = QEventLoop()

    window.convert_button.click()
    window._conversion_thread.finished.connect(event_loop.quit)
    QTimer.singleShot(120_000, event_loop.quit)
    event_loop.exec()
    QApplication.processEvents()

    assert window.produced_files_list.count() == 1
    assert window.status_label.text() == "Terminé : Me at the zoo.mp3"
    assert window._conversion_thread is None and window.url_input.text() == ""


def test_unknown_saved_bitrate_falls_back_to_default(
    application: QApplication,
    settings: QSettings,
) -> None:
    """Vérifie qu'un débit enregistré devenu invalide est remplacé par le débit par défaut."""
    settings.setValue(SETTING_BITRATE, 999)

    main_window = MainWindow(settings)

    assert main_window.bitrate_combo.currentData() == 192
    main_window.close()
