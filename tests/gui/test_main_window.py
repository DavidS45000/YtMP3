"""Tests de la fenêtre principale, affichée hors écran, fils de travail simulés."""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QEventLoop, QMimeData, QObject, QPointF, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QDropEvent, QGuiApplication
from PySide6.QtWidgets import QApplication

from youtubemp3.config import DEFAULT_BITRATE_KBPS
from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import ProgressUpdate
from youtubemp3.gui import main_window as main_window_module
from youtubemp3.gui.main_window import (
    SETTING_BITRATE,
    SETTING_INCLUDE_PLAYLISTS,
    SETTING_OUTPUT_DIRECTORY,
    SETTING_VERSION,
    SETTING_WATCH_CLIPBOARD,
    SETTINGS_VERSION,
    MainWindow,
)
from youtubemp3.io.metadata import LinkMetadata

FIRST_LINK = "https://youtu.be/aaaaaaaaaaa"
SECOND_LINK = "https://www.youtube.com/watch?v=bbbbbbbbbbb"


class FakeConversionThread(QObject):
    """Remplace le fil de conversion : le test émet lui-même les signaux.

    Attributes:
        instances: Fils créés depuis le début du test, dans l'ordre.
    """

    instances: list["FakeConversionThread"] = []  # noqa: RUF012 — registre volontairement partagé
    progressed = Signal(int, object)
    succeeded = Signal(int, list)
    failed = Signal(int, str)
    cancelled = Signal(int)
    finished = Signal()

    def __init__(self, item_id: int, request: ConversionRequest) -> None:
        """Enregistre le fil sans rien lancer.

        Args:
            item_id: Identifiant de l'élément converti.
            request: Demande de conversion.
        """
        super().__init__()
        self.item_id = item_id
        self.request = request
        self.started = False
        self.cancel_requested = False
        FakeConversionThread.instances.append(self)

    def start(self) -> None:
        """Note le démarrage demandé."""
        self.started = True

    def request_cancel(self) -> None:
        """Note la demande d'annulation."""
        self.cancel_requested = True

    def wait(self, deadline_ms: int | None = None) -> bool:
        """Simule un fil déjà terminé.

        Args:
            deadline_ms: Délai maximal, ignoré.

        Returns:
            Toujours `True`.
        """
        return True


class FakeMetadataThread(QObject):
    """Remplace le fil de lecture des titres : aucune requête vers YouTube.

    Attributes:
        resolved: Signal émis par le test avec un titre.
        unresolved: Signal émis par le test sans titre.
    """

    resolved = Signal(int, object)
    unresolved = Signal(int, str)

    def __init__(self) -> None:
        """Prépare un fil inerte qui note les demandes."""
        super().__init__()
        self.requested_ids: list[int] = []
        self.stopped = False

    def enqueue(self, item_id: int, request: ConversionRequest) -> None:
        """Note une demande de titre.

        Args:
            item_id: Identifiant de l'élément.
            request: Demande de conversion.
        """
        self.requested_ids.append(item_id)

    def start(self) -> None:
        """Ne lance rien."""

    def stop(self) -> None:
        """Note l'arrêt demandé."""
        self.stopped = True

    def wait(self, deadline_ms: int | None = None) -> bool:
        """Simule un fil déjà arrêté.

        Args:
            deadline_ms: Délai maximal, ignoré.

        Returns:
            Toujours `True`.
        """
        return True


@pytest.fixture
def window(
    application: QApplication,
    settings: QSettings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[MainWindow]:
    """Fournit une fenêtre aux fils simulés, presse-papiers vidé, sortie temporaire.

    Args:
        application: Application Qt, requise avant toute fenêtre.
        settings: Préférences isolées.
        tmp_path: Dossier temporaire du test, utilisé comme dossier de sortie.
        monkeypatch: Remplacement des fils de travail.

    Yields:
        Fenêtre construite et non affichée.
    """
    FakeConversionThread.instances = []
    monkeypatch.setattr(main_window_module, "ConversionThread", FakeConversionThread)
    monkeypatch.setattr(main_window_module, "MetadataThread", FakeMetadataThread)
    QGuiApplication.clipboard().clear()
    settings.setValue(SETTING_OUTPUT_DIRECTORY, str(tmp_path))
    main_window = MainWindow(settings)
    yield main_window
    main_window.close()


def current_thread(window: MainWindow) -> FakeConversionThread:
    """Donne le fil de conversion simulé en cours.

    Args:
        window: Fenêtre testée.

    Returns:
        Le dernier fil créé.
    """
    return FakeConversionThread.instances[-1]


def finish_current(window: MainWindow, produced_file: Path | None = None) -> None:
    """Termine avec succès la conversion en cours, comme le ferait le vrai fil.

    Args:
        window: Fenêtre testée.
        produced_file: MP3 annoncé ; un nom par défaut sinon.
    """
    thread = current_thread(window)
    thread.succeeded.emit(thread.item_id, [produced_file or Path("titre.mp3")])
    thread.finished.emit()


def test_add_links_queues_all_and_starts_first(window: MainWindow) -> None:
    """Vérifie qu'un bloc de liens remplit la setlist et lance la première conversion."""
    added_count = window.add_links(f"{FIRST_LINK}\n{SECOND_LINK}")

    assert added_count == 2
    assert window.setlist_view.model().rowCount() == 2
    assert [item.status for item in window._queue.items] == ["active", "pending"]
    assert current_thread(window).started and current_thread(window).item_id == 1
    assert window._metadata_thread.requested_ids == [1, 2]
    assert window.feedback_label.text() == "2 liens ajoutés"
    assert window.sheet_title.text() == "SETLIST · 2 TITRES"


def test_add_links_reports_duplicates_and_rejects(window: MainWindow) -> None:
    """Vérifie le retour quand rien n'est ajouté : doublon et texte étranger."""
    window.add_links(FIRST_LINK)

    added_count = window.add_links(f"{FIRST_LINK} https://vimeo.com/123")

    assert added_count == 0
    assert window.feedback_label.text() == (
        "1 déjà dans la setlist · 1 ignoré (pas un lien YouTube exploitable)"
    )
    assert window.feedback_label.property("tone") == "problem"


def test_add_button_clears_input_only_when_link_kept(window: MainWindow) -> None:
    """Vérifie que le champ garde un texte refusé, pour pouvoir le corriger."""
    window.link_input.setText("pas un lien")
    window.add_button.click()
    kept_text = window.link_input.text()
    window.link_input.setText(FIRST_LINK)
    window.add_button.click()

    assert kept_text == "pas un lien"
    assert window.link_input.text() == ""
    assert window.feedback_label.text() == "1 lien ajouté"


def test_new_links_use_current_settings(window: MainWindow) -> None:
    """Vérifie que débit et choix « playlists entières » s'appliquent aux liens ajoutés."""
    window.bitrate_combo.setCurrentIndex(window.bitrate_combo.findData(320))
    window.playlist_switch.setChecked(True)

    window.add_links("https://www.youtube.com/watch?v=aaaaaaaaaaa&list=PL123")

    request = window._queue.items[0].request
    assert request.bitrate_kbps == 320 and request.targets_playlist


def test_progress_then_success_chains_next_item(window: MainWindow) -> None:
    """Vérifie l'enchaînement : avancement, succès, trait de marqueur, conversion suivante."""
    window.add_links(f"{FIRST_LINK} {SECOND_LINK}")
    first_thread = current_thread(window)
    first_thread.progressed.emit(1, ProgressUpdate("downloading", "Titre", 0.4, None, None))

    finish_current(window)

    first_item, second_item = window._queue.items
    assert first_item.title == "Titre" and first_item.status == "done"
    assert window.setlist_view.strike_progress(1) < 1.0
    assert second_item.status == "active" and current_thread(window).item_id == 2


def test_failure_then_retry_requeues_item(window: MainWindow) -> None:
    """Vérifie qu'un échec reste affiché et qu'une relance le reconvertit."""
    window.add_links(FIRST_LINK)
    thread = current_thread(window)
    thread.failed.emit(1, "Vidéo indisponible")
    thread.finished.emit()
    failed_status = window._queue.items[0].status

    window._on_row_action(1, "retry")

    assert failed_status == "failed"
    assert window._queue.items[0].status == "active"
    assert len(FakeConversionThread.instances) == 2


def test_cancel_action_stops_active_conversion(window: MainWindow) -> None:
    """Vérifie que l'annulation d'une ligne en cours est transmise au fil."""
    window.add_links(FIRST_LINK)

    window._on_row_action(1, "cancel")
    current_thread(window).cancelled.emit(1)

    assert current_thread(window).cancel_requested
    assert window._queue.items[0].status == "cancelled"


def test_remove_action_drops_pending_item(window: MainWindow) -> None:
    """Vérifie qu'une piste en attente peut être retirée."""
    window.add_links(f"{FIRST_LINK} {SECOND_LINK}")

    window._on_row_action(2, "remove")

    assert [item.item_id for item in window._queue.items] == [1]
    assert window.sheet_title.text() == "SETLIST · 1 TITRE"


def test_reveal_missing_file_says_so(window: MainWindow, tmp_path: Path) -> None:
    """Vérifie qu'un MP3 déplacé depuis est signalé au lieu d'ouvrir l'Explorateur."""
    window.add_links(FIRST_LINK)
    finish_current(window, tmp_path / "absent.mp3")

    window._on_row_action(1, "reveal")

    assert window.feedback_label.text().startswith("Fichier introuvable")


def test_clear_finished_keeps_pending(window: MainWindow) -> None:
    """Vérifie que « Vider les terminés » ne retire que les pistes prêtes."""
    window.add_links(f"{FIRST_LINK} {SECOND_LINK}")
    finish_current(window)
    enabled_before = window.clear_button.isEnabled()

    window._clear_finished()

    assert enabled_before
    assert [item.item_id for item in window._queue.items] == [2]
    assert window.feedback_label.text() == "1 ligne retirée."


def test_batch_end_is_announced_once(window: MainWindow, caplog: pytest.LogCaptureFixture) -> None:
    """Vérifie que la fin de la setlist est annoncée une fois, avec le bilan."""
    caplog.set_level(logging.INFO, logger="youtubemp3")
    window.add_links(FIRST_LINK)
    finish_current(window)
    window._start_next_conversion()

    announcements = [record for record in caplog.records if "Setlist terminée" in record.message]
    assert [record.getMessage() for record in announcements] == ["Setlist terminée : 1 MP3 prêt"]


def test_metadata_sets_title_and_detail(window: MainWindow) -> None:
    """Vérifie qu'un titre lu en arrière-plan remplace l'identifiant affiché."""
    window.add_links(FIRST_LINK)

    window._metadata_thread.resolved.emit(1, LinkMetadata("Me at the zoo", "0:19"))

    item = window._queue.items[0]
    assert (item.title, item.detail) == ("Me at the zoo", "0:19")


def test_clipboard_watch_adds_copied_links(window: MainWindow) -> None:
    """Vérifie qu'un lien copié rejoint la setlist seulement quand la surveillance est active."""
    QGuiApplication.clipboard().setText(FIRST_LINK)
    window._on_clipboard_changed()
    count_while_off = len(window._queue.items)
    window.clipboard_switch.setChecked(True)

    QGuiApplication.clipboard().setText(SECOND_LINK)
    window._on_clipboard_changed()

    assert count_while_off == 0
    assert len(window._queue.items) == 1


def test_drop_adds_links(window: MainWindow) -> None:
    """Vérifie qu'un texte déposé sur la fenêtre ajoute ses liens."""
    mime_data = QMimeData()
    mime_data.setText(f"{FIRST_LINK}\n{SECOND_LINK}")
    drop_event = QDropEvent(
        QPointF(10, 10),
        Qt.DropAction.CopyAction,
        mime_data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )

    window.dropEvent(drop_event)

    assert len(window._queue.items) == 2


def test_close_stops_background_threads(window: MainWindow) -> None:
    """Vérifie que la fermeture annule la conversion et arrête la lecture des titres."""
    window.add_links(FIRST_LINK)

    window.close()

    assert current_thread(window).cancel_requested
    assert window._metadata_thread.stopped


def test_settings_are_restored_and_saved(
    application: QApplication,
    settings: QSettings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Vérifie que les préférences de la session précédente sont reprises puis enregistrées."""
    monkeypatch.setattr(main_window_module, "MetadataThread", FakeMetadataThread)
    settings.setValue(SETTING_OUTPUT_DIRECTORY, str(tmp_path / "Musique"))
    settings.setValue(SETTING_VERSION, SETTINGS_VERSION)
    settings.setValue(SETTING_BITRATE, 256)
    settings.setValue(SETTING_WATCH_CLIPBOARD, True)

    main_window = MainWindow(settings)
    restored = (
        main_window._output_directory,
        main_window.bitrate_combo.currentData(),
        main_window.clipboard_switch.isChecked(),
        main_window.directory_button.text(),
    )
    main_window.playlist_switch.setChecked(True)
    main_window.close()

    assert restored == (tmp_path / "Musique", 256, True, "Musique")
    assert settings.value(SETTING_INCLUDE_PLAYLISTS, type=bool) is True


def test_unknown_saved_bitrate_falls_back_to_default(
    application: QApplication,
    settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Vérifie qu'un débit enregistré devenu invalide est remplacé par le débit par défaut."""
    monkeypatch.setattr(main_window_module, "MetadataThread", FakeMetadataThread)
    settings.setValue(SETTING_BITRATE, 999)

    main_window = MainWindow(settings)

    assert main_window.bitrate_combo.currentData() == DEFAULT_BITRATE_KBPS
    main_window.close()


def test_default_bitrate_is_mp3_maximum(window: MainWindow) -> None:
    """Vérifie qu'une première ouverture convertit à 320 kbit/s, maximum du MP3."""
    assert window.bitrate_combo.currentData() == 320
    assert window.bitrate_combo.currentText() == "MP3 320 kbit/s · max"


def test_old_settings_move_to_new_default_bitrate(
    application: QApplication,
    settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Vérifie que l'ancien débit par défaut, enregistré d'office, passe au maximum une fois."""
    monkeypatch.setattr(main_window_module, "MetadataThread", FakeMetadataThread)
    settings.setValue(SETTING_BITRATE, 192)

    main_window = MainWindow(settings)
    migrated_bitrate = main_window.bitrate_combo.currentData()
    main_window.close()

    assert migrated_bitrate == 320
    assert settings.value(SETTING_VERSION, type=int) == SETTINGS_VERSION
    assert settings.value(SETTING_BITRATE, type=int) == 320


def test_clipboard_link_prefills_input(
    application: QApplication,
    settings: QSettings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Vérifie qu'un lien copié avant l'ouverture est proposé dans le champ."""
    monkeypatch.setattr(main_window_module, "MetadataThread", FakeMetadataThread)
    QGuiApplication.clipboard().setText(FIRST_LINK)

    main_window = MainWindow(settings)

    assert main_window.link_input.text() == FIRST_LINK
    main_window.close()


@pytest.mark.integration
@pytest.mark.slow
def test_real_conversion_from_window(
    application: QApplication,
    settings: QSettings,
    tmp_path: Path,
) -> None:
    """Vérifie le parcours complet avec les vrais fils : lien ajouté, titre lu, MP3 produit."""
    QGuiApplication.clipboard().clear()
    settings.setValue(SETTING_OUTPUT_DIRECTORY, str(tmp_path))
    main_window = MainWindow(settings)
    event_loop = QEventLoop()
    poll_timer = QTimer()
    poll_timer.timeout.connect(
        lambda: (
            main_window._queue.summary().done
            and main_window._conversion_thread is None
            and event_loop.quit()
        )
    )
    poll_timer.start(200)
    QTimer.singleShot(120_000, event_loop.quit)

    main_window.add_links("https://youtu.be/jNQXAC9IVRw")
    event_loop.exec()
    poll_timer.stop()
    main_window.close()

    item = main_window._queue.items[0]
    assert item.status == "done", item.error_message
    assert item.produced_files == [tmp_path / "Me at the zoo.mp3"]
    assert item.title == "Me at the zoo"
