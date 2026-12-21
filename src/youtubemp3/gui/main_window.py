"""Fenêtre principale : la scène, la setlist et le journal."""

import ctypes
import logging
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDesktopServices,
    QDragEnterEvent,
    QDropEvent,
    QGuiApplication,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from youtubemp3.config import (
    APPLICATION_NAME,
    AUDIO_BITRATES_KBPS,
    DEFAULT_BITRATE_KBPS,
    DEFAULT_OUTPUT_DIRECTORY,
)
from youtubemp3.core.options import ConversionRequest
from youtubemp3.core.progress import ProgressUpdate
from youtubemp3.core.queue import (
    ConversionQueue,
    DuplicateItemError,
    describe_add_result,
    describe_summary,
)
from youtubemp3.core.urls import split_youtube_links
from youtubemp3.gui import theme
from youtubemp3.gui.log_bridge import LogBridge
from youtubemp3.gui.log_panel import LogPanel
from youtubemp3.gui.setlist import SetlistModel, SetlistView
from youtubemp3.gui.widgets import LinkInput, SheetFrame, ToggleSwitch
from youtubemp3.gui.workers import ConversionThread, MetadataThread, UpdateThread
from youtubemp3.io.metadata import LinkMetadata
from youtubemp3.io.updater import installed_ytdlp_version

logger = logging.getLogger(__name__)

SETTING_OUTPUT_DIRECTORY = "output_directory"
SETTING_BITRATE = "bitrate_kbps"
SETTING_INCLUDE_PLAYLISTS = "include_playlists"
SETTING_WATCH_CLIPBOARD = "watch_clipboard"
SETTING_GEOMETRY = "window_geometry"
SETTING_VERSION = "settings_version"
# Version 2 : débit par défaut passé de 192 à 320 kbit/s.
SETTINGS_VERSION = 2
FEEDBACK_DURATION_MS = 6000
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_CAPTION_COLOR = 35


def apply_dark_title_bar(window: QWidget) -> None:
    """Passe la barre de titre Windows dans la couleur de la scène.

    Sans effet hors de Windows ou sur une version qui ignore ces attributs.

    Args:
        window: Fenêtre de premier niveau, déjà créée.
    """
    if sys.platform != "win32":
        return
    window_handle = int(window.winId())
    enabled = ctypes.c_int(1)
    # COLORREF : 0x00BBGGRR.
    caption_color = ctypes.c_int(0x001A1617)
    dwmapi = ctypes.windll.dwmapi
    for attribute, value in (
        (DWMWA_USE_IMMERSIVE_DARK_MODE, enabled),
        (DWMWA_CAPTION_COLOR, caption_color),
    ):
        dwmapi.DwmSetWindowAttribute(
            window_handle, attribute, ctypes.byref(value), ctypes.sizeof(value)
        )


class MainWindow(QMainWindow):
    """Fenêtre unique de l'application.

    Attributes:
        link_input: Champ de collage des liens.
        add_button: Ajoute le contenu du champ à la setlist.
        feedback_label: Retour du dernier ajout (liens ajoutés, ignorés).
        bitrate_combo: Choix du débit MP3.
        playlist_switch: Convertir la playlist entière d'un lien vidéo issu d'une playlist.
        clipboard_switch: Ajouter automatiquement chaque lien YouTube copié.
        sheet_title: En-tête de la setlist, avec le nombre de titres.
        summary_label: Décompte de la setlist par état.
        setlist_view: La setlist.
        log_panel: Journal en direct, en pied de fenêtre.
    """

    def __init__(self, settings: QSettings, log_bridge: LogBridge | None = None) -> None:
        """Construit la fenêtre, restaure les préférences et démarre la lecture des titres.

        Args:
            settings: Stockage persistant des préférences.
            log_bridge: Relais du journal vers l'interface ; sans relais, le journal reste vide.
        """
        super().__init__()
        self._settings = settings
        self._queue = ConversionQueue()
        self._model = SetlistModel(self._queue)
        self._conversion_thread: ConversionThread | None = None
        self._update_thread: UpdateThread | None = None
        self._last_clipboard_text = QGuiApplication.clipboard().text()
        self._converted_in_batch = 0
        self._failed_in_batch = 0
        self._restoring_settings = True

        self.setWindowTitle(APPLICATION_NAME)
        self.setWindowIcon(theme.application_icon())
        self.setMinimumSize(820, 600)
        self.resize(980, 720)
        self.setAcceptDrops(True)
        self._build_widgets()
        self._build_tray_icon()
        self._restore_settings()
        self._refresh_header()

        self._metadata_thread = MetadataThread()
        self._metadata_thread.resolved.connect(self._on_metadata_resolved)
        self._metadata_thread.unresolved.connect(self._on_metadata_unresolved)
        self._metadata_thread.start()

        if log_bridge is not None:
            log_bridge.entry_logged.connect(self.log_panel.append)
        QGuiApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)
        self._feedback_timer = QTimer(self)
        self._feedback_timer.setSingleShot(True)
        self._feedback_timer.timeout.connect(lambda: self._show_feedback(""))
        if not self.clipboard_switch.isChecked():
            self._prefill_from_clipboard()

    # ------------------------------------------------------------------ construction

    def _build_widgets(self) -> None:
        """Crée la scène, la feuille et le pied de fenêtre."""
        brand = QLabel("YOUTUBE MP3")
        brand.setObjectName("brand")

        self.link_input = LinkInput()
        self.link_input.returnPressed.connect(self._add_from_input)
        self.link_input.linksPasted.connect(lambda text: self.add_links(text, source="collage"))
        self.add_button = QPushButton("AJOUTER")
        self.add_button.setObjectName("primaryButton")
        self.add_button.setIcon(theme.icon("plus", theme.INK, 18))
        self.add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_button.clicked.connect(self._add_from_input)
        input_row = QHBoxLayout()
        input_row.setSpacing(10)
        input_row.addWidget(self.link_input, stretch=1)
        input_row.addWidget(self.add_button)

        self.feedback_label = QLabel()
        self.feedback_label.setObjectName("feedback")
        self.feedback_label.setFixedHeight(18)

        self.directory_button = QPushButton()
        self.directory_button.setIcon(theme.icon("folder", theme.STAGE_TEXT, 16))
        self.directory_button.clicked.connect(self._choose_output_directory)
        self.bitrate_combo = QComboBox()
        self.bitrate_combo.setToolTip(
            "Débit des MP3 : 320 kbit/s est le maximum du format, le plus fidèle à la source"
        )
        for bitrate_kbps in AUDIO_BITRATES_KBPS:
            suffix = " · max" if bitrate_kbps == max(AUDIO_BITRATES_KBPS) else ""
            self.bitrate_combo.addItem(f"MP3 {bitrate_kbps} kbit/s{suffix}", userData=bitrate_kbps)
        self.bitrate_combo.currentIndexChanged.connect(self._save_settings)
        self.playlist_switch = ToggleSwitch("Playlists entières")
        self.playlist_switch.setToolTip(
            "Pour un lien de vidéo issue d'une playlist, convertir toute la playlist"
        )
        self.playlist_switch.toggled.connect(self._save_settings)
        self.clipboard_switch = ToggleSwitch("Surveiller le presse-papiers")
        self.clipboard_switch.setToolTip("Chaque lien YouTube copié rejoint la setlist")
        self.clipboard_switch.toggled.connect(self._save_settings)
        settings_row = QHBoxLayout()
        settings_row.setSpacing(16)
        settings_row.addWidget(self.directory_button)
        settings_row.addWidget(self.bitrate_combo)
        settings_row.addSpacing(6)
        settings_row.addWidget(self.playlist_switch)
        settings_row.addWidget(self.clipboard_switch)
        settings_row.addStretch(1)

        stage_layout = QVBoxLayout()
        stage_layout.setContentsMargins(24, 16, 24, 6)
        stage_layout.setSpacing(8)
        stage_layout.addWidget(brand)
        stage_layout.addLayout(input_row)
        stage_layout.addWidget(self.feedback_label)
        stage_layout.addLayout(settings_row)

        self.sheet = SheetFrame()
        self.sheet_title = QLabel()
        self.sheet_title.setObjectName("sheetTitle")
        self.summary_label = QLabel()
        self.summary_label.setObjectName("sheetSummary")
        self.clear_button = QPushButton("Vider les terminés")
        self.clear_button.setObjectName("sheetButton")
        self.clear_button.setIcon(theme.icon("broom", theme.INK, 16))
        self.clear_button.clicked.connect(self._clear_finished)
        header_row = QHBoxLayout()
        header_row.setSpacing(14)
        header_row.addWidget(self.sheet_title)
        header_row.addWidget(self.summary_label, alignment=Qt.AlignmentFlag.AlignBottom)
        header_row.addStretch(1)
        header_row.addWidget(self.clear_button)
        rule = QWidget()
        rule.setFixedHeight(2)
        rule.setStyleSheet(f"background: {theme.INK};")
        self.setlist_view = SetlistView()
        self.setlist_view.setModel(self._model)
        self.setlist_view.actionRequested.connect(self._on_row_action)
        self.setlist_view.doubleClicked.connect(self._on_row_double_clicked)
        self.setlist_view.customContextMenuRequested.connect(self._show_row_menu)
        self.sheet.content_layout.addLayout(header_row)
        self.sheet.content_layout.addWidget(rule)
        self.sheet.content_layout.addWidget(self.setlist_view, stretch=1)

        self.log_panel = LogPanel()
        open_directory_button = QPushButton("Ouvrir le dossier")
        open_directory_button.setObjectName("footerButton")
        open_directory_button.setIcon(theme.icon("folder", theme.STAGE_TEXT, 16))
        open_directory_button.clicked.connect(self._open_output_directory)
        self.update_button = QPushButton(f"yt-dlp {installed_ytdlp_version()}")
        self.update_button.setObjectName("footerButton")
        self.update_button.setIcon(theme.icon("update", theme.STAGE_TEXT, 16))
        self.update_button.setToolTip(
            "Mettre à jour yt-dlp : utile si YouTube refuse des vidéos qui marchaient avant"
        )
        self.update_button.clicked.connect(self._start_update)
        self.log_panel.add_trailing_widget(open_directory_button)
        self.log_panel.add_trailing_widget(self.update_button)

        central_widget = QWidget()
        central_widget.setObjectName("stage")
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(stage_layout)
        sheet_holder = QVBoxLayout()
        sheet_holder.setContentsMargins(10, 0, 10, 0)
        sheet_holder.addWidget(self.sheet)
        layout.addLayout(sheet_holder, stretch=1)
        layout.addSpacing(16)
        layout.addWidget(self.log_panel)
        self.setCentralWidget(central_widget)

    def _build_tray_icon(self) -> None:
        """Crée l'icône de la zone de notification, qui porte la notification de fin."""
        self.tray_icon = QSystemTrayIcon(theme.application_icon(), self)
        self.tray_icon.setToolTip(APPLICATION_NAME)
        self.tray_icon.activated.connect(lambda reason: self._bring_to_front())
        self.tray_icon.messageClicked.connect(self._bring_to_front)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon.show()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Applique la barre de titre sombre au premier affichage.

        Args:
            event: Événement d'affichage.
        """
        super().showEvent(event)
        apply_dark_title_bar(self)

    # ------------------------------------------------------------------ préférences

    def _restore_settings(self) -> None:
        """Recharge les préférences et la géométrie de la dernière session."""
        self._restoring_settings = True
        saved_directory = self._settings.value(SETTING_OUTPUT_DIRECTORY, "", type=str)
        self._set_output_directory(Path(saved_directory or DEFAULT_OUTPUT_DIRECTORY))
        saved_bitrate = self._settings.value(SETTING_BITRATE, DEFAULT_BITRATE_KBPS, type=int)
        if self._settings.value(SETTING_VERSION, 1, type=int) < SETTINGS_VERSION:
            # Les versions précédentes enregistraient l'ancien débit par défaut à chaque
            # fermeture, sans choix de l'utilisateur : on repart du nouveau défaut.
            saved_bitrate = DEFAULT_BITRATE_KBPS
        bitrate_index = self.bitrate_combo.findData(saved_bitrate)
        if bitrate_index < 0:
            bitrate_index = self.bitrate_combo.findData(DEFAULT_BITRATE_KBPS)
        self.bitrate_combo.setCurrentIndex(bitrate_index)
        self.playlist_switch.setChecked(
            self._settings.value(SETTING_INCLUDE_PLAYLISTS, False, type=bool)
        )
        self.clipboard_switch.setChecked(
            self._settings.value(SETTING_WATCH_CLIPBOARD, False, type=bool)
        )
        geometry = self._settings.value(SETTING_GEOMETRY)
        if isinstance(geometry, QByteArray):
            self.restoreGeometry(geometry)
        self._restoring_settings = False

    def _save_settings(self) -> None:
        """Enregistre les préférences courantes, sauf pendant leur restauration."""
        if self._restoring_settings:
            # Chaque réglage restauré émet son signal : enregistrer à ce moment écraserait
            # les réglages suivants, pas encore relus.
            return
        self._settings.setValue(SETTING_VERSION, SETTINGS_VERSION)
        self._settings.setValue(SETTING_OUTPUT_DIRECTORY, str(self._output_directory))
        self._settings.setValue(SETTING_BITRATE, self.bitrate_combo.currentData())
        self._settings.setValue(SETTING_INCLUDE_PLAYLISTS, self.playlist_switch.isChecked())
        self._settings.setValue(SETTING_WATCH_CLIPBOARD, self.clipboard_switch.isChecked())

    def _set_output_directory(self, directory: Path) -> None:
        """Change le dossier de sortie affiché et utilisé.

        Args:
            directory: Nouveau dossier de sortie.
        """
        self._output_directory = directory
        display_text = self.directory_button.fontMetrics().elidedText(
            directory.name or str(directory), Qt.TextElideMode.ElideMiddle, 180
        )
        self.directory_button.setText(display_text)
        self.directory_button.setToolTip(f"Dossier des MP3 : {directory}\nCliquer pour changer")

    def _choose_output_directory(self) -> None:
        """Ouvre le sélecteur de dossier et retient le dossier choisi."""
        chosen_directory = QFileDialog.getExistingDirectory(
            self, "Dossier de destination des MP3", str(self._output_directory)
        )
        if chosen_directory:
            self._set_output_directory(Path(chosen_directory))
            self._save_settings()

    def _open_output_directory(self) -> None:
        """Ouvre le dossier de sortie dans l'Explorateur, en le créant au besoin."""
        self._output_directory.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._output_directory)))

    # ------------------------------------------------------------------ ajout de liens

    def add_links(self, text: str, source: str = "saisie") -> int:
        """Ajoute à la setlist tous les liens YouTube trouvés dans un texte.

        Args:
            text: Texte saisi, collé, déposé ou copié.
            source: Origine du texte, reprise dans le journal.

        Returns:
            Nombre de liens ajoutés.
        """
        batch = split_youtube_links(text)
        added_count = 0
        duplicate_count = 0
        for link in batch.links:
            request = ConversionRequest(
                link=link,
                output_directory=self._output_directory,
                bitrate_kbps=self.bitrate_combo.currentData(),
                include_playlist=self.playlist_switch.isChecked(),
            )
            try:
                item = self._queue.add(request)
            except DuplicateItemError:
                duplicate_count += 1
                continue
            added_count += 1
            self._metadata_thread.enqueue(item.item_id, request)
            logger.info("Ajouté (%s) : %s", source, item.download_url)
        if added_count:
            self._model.reload()
            self._refresh_header()
            self._start_next_conversion()
        message = describe_add_result(added_count, duplicate_count, len(batch.rejected))
        self._show_feedback(message, problem=added_count == 0)
        return added_count

    def _add_from_input(self) -> None:
        """Ajoute le contenu du champ de saisie, qui se vide si un lien a été retenu."""
        if self.add_links(self.link_input.text()) or not self.link_input.text().strip():
            self.link_input.clear()

    def _prefill_from_clipboard(self) -> None:
        """Préremplit le champ si le presse-papiers contient un lien YouTube."""
        clipboard_text = QGuiApplication.clipboard().text().strip()
        if split_youtube_links(clipboard_text).links:
            self.link_input.setText(clipboard_text)

    def _on_clipboard_changed(self) -> None:
        """Ajoute les liens YouTube copiés quand la surveillance est active."""
        clipboard_text = QGuiApplication.clipboard().text()
        if clipboard_text == self._last_clipboard_text:
            return
        self._last_clipboard_text = clipboard_text
        if self.clipboard_switch.isChecked() and split_youtube_links(clipboard_text).links:
            self.add_links(clipboard_text, source="presse-papiers")

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Accepte le dépôt de liens ou de texte.

        Args:
            event: Événement d'entrée de glisser-déposer.
        """
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Ajoute les liens déposés sur la fenêtre.

        Args:
            event: Événement de dépôt.
        """
        mime_data = event.mimeData()
        dropped_texts = [url.toString() for url in mime_data.urls()]
        if mime_data.hasText():
            dropped_texts.append(mime_data.text())
        self.add_links("\n".join(dropped_texts), source="dépôt")
        event.acceptProposedAction()

    def _show_feedback(self, message: str, problem: bool = False) -> None:
        """Affiche un retour bref sous le champ de saisie.

        Args:
            message: Texte du retour ; vide pour effacer.
            problem: Si le retour signale que rien n'a été ajouté.
        """
        self.feedback_label.setText(message)
        self.feedback_label.setProperty("tone", "problem" if problem else "")
        self.feedback_label.style().unpolish(self.feedback_label)
        self.feedback_label.style().polish(self.feedback_label)
        if message:
            self._feedback_timer.start(FEEDBACK_DURATION_MS)

    # ------------------------------------------------------------------ file d'attente

    def _refresh_header(self) -> None:
        """Met à jour l'en-tête de la feuille et l'état des boutons qui en dépendent."""
        summary = self._queue.summary()
        noun = "titre" if summary.total <= 1 else "titres"
        self.sheet_title.setText(f"SETLIST · {summary.total} {noun}".upper())
        self.summary_label.setText(describe_summary(summary) if summary.total else "")
        self.clear_button.setEnabled(bool(summary.done or summary.cancelled))
        busy = summary.active > 0
        self.setlist_view.set_busy(busy)
        self.log_panel.set_busy(busy)

    def _start_next_conversion(self) -> None:
        """Lance la conversion suivante si aucune ne tourne."""
        if self._conversion_thread is not None:
            return
        next_item = self._queue.next_pending()
        if next_item is None:
            self._notify_batch_finished()
            return
        self._queue.start(next_item.item_id)
        thread = ConversionThread(next_item.item_id, next_item.request)
        thread.progressed.connect(self._on_progress)
        thread.succeeded.connect(self._on_conversion_succeeded)
        thread.failed.connect(self._on_conversion_failed)
        thread.cancelled.connect(self._on_conversion_cancelled)
        thread.finished.connect(self._on_conversion_thread_finished)
        self._conversion_thread = thread
        self._model.refresh_item(next_item.item_id)
        self._refresh_header()
        thread.start()

    def _on_progress(self, item_id: int, update: ProgressUpdate) -> None:
        """Enregistre l'avancement d'un élément et redessine sa ligne.

        Args:
            item_id: Identifiant de l'élément.
            update: Avancement reçu.
        """
        try:
            self._queue.update_progress(item_id, update)
        except (KeyError, ValueError):
            return
        self._model.refresh_item(item_id)

    def _on_conversion_succeeded(self, item_id: int, produced_files: list[Path]) -> None:
        """Marque un élément converti et lance le trait de marqueur.

        Args:
            item_id: Identifiant de l'élément.
            produced_files: MP3 produits.
        """
        item = self._queue.complete(item_id, produced_files)
        self._converted_in_batch += len(produced_files)
        logger.info("Prêt : %s (%d MP3)", item.display_title, len(produced_files))
        self.setlist_view.animate_strike(item_id)
        self._model.refresh_item(item_id)

    def _on_conversion_failed(self, item_id: int, message: str) -> None:
        """Marque un élément en échec.

        Args:
            item_id: Identifiant de l'élément.
            message: Raison lisible de l'échec.
        """
        item = self._queue.fail(item_id, message)
        self._failed_in_batch += 1
        logger.warning("Échec : %s — %s", item.display_title, message)
        self._model.refresh_item(item_id)

    def _on_conversion_cancelled(self, item_id: int) -> None:
        """Marque un élément annulé.

        Args:
            item_id: Identifiant de l'élément.
        """
        item = self._queue.cancel(item_id)
        logger.info("Annulé : %s", item.display_title)
        self._model.refresh_item(item_id)

    def _on_conversion_thread_finished(self) -> None:
        """Libère le fil de conversion et enchaîne sur l'élément suivant."""
        if self._conversion_thread is not None:
            self._conversion_thread.deleteLater()
        self._conversion_thread = None
        self._refresh_header()
        self._start_next_conversion()

    def _notify_batch_finished(self) -> None:
        """Annonce la fin de la setlist par une notification Windows, une fois par lot."""
        if not (self._converted_in_batch or self._failed_in_batch):
            return
        noun = "MP3 prêt" if self._converted_in_batch == 1 else "MP3 prêts"
        body = f"{self._converted_in_batch} {noun}"
        if self._failed_in_batch:
            body += f" · {self._failed_in_batch} en échec"
        logger.info("Setlist terminée : %s", body)
        if self.tray_icon.isVisible():
            self.tray_icon.showMessage(
                "Setlist terminée", body, theme.application_icon(), FEEDBACK_DURATION_MS
            )
        QApplication.alert(self)
        self._converted_in_batch = 0
        self._failed_in_batch = 0

    def _on_metadata_resolved(self, item_id: int, metadata: LinkMetadata) -> None:
        """Affiche le vrai titre d'un élément dès qu'il est connu.

        Args:
            item_id: Identifiant de l'élément.
            metadata: Titre et information secondaire.
        """
        try:
            item = self._queue.get(item_id)
        except KeyError:
            return
        if item.request.targets_playlist or item.title is None:
            item.title = metadata.title
        item.detail = metadata.detail
        self._model.refresh_item(item_id)

    def _on_metadata_unresolved(self, item_id: int, message: str) -> None:
        """Journalise un titre introuvable ; la conversion dira si le lien est vraiment mort.

        Args:
            item_id: Identifiant de l'élément.
            message: Raison donnée par YouTube.
        """
        logger.debug("Titre introuvable pour l'élément %d : %s", item_id, message)

    # ------------------------------------------------------------------ actions sur les lignes

    def _on_row_action(self, item_id: int, action: str) -> None:
        """Exécute l'action demandée sur une ligne de la setlist.

        Args:
            item_id: Identifiant de l'élément.
            action: `remove`, `cancel`, `reveal` ou `retry`.
        """
        try:
            item = self._queue.get(item_id)
        except KeyError:
            return
        if action == "cancel" and self._conversion_thread is not None:
            if self._conversion_thread.item_id == item_id:
                self._conversion_thread.request_cancel()
                self._show_feedback("Annulation de la piste en cours…")
            return
        if action == "reveal" and item.produced_files:
            self._reveal_file(item.produced_files[0])
            return
        try:
            if action == "remove":
                self._queue.remove(item_id)
            elif action == "retry":
                self._queue.retry(item_id)
                self._metadata_thread.enqueue(item_id, item.request)
            else:
                return
        except ValueError:
            return
        self._model.reload()
        self._refresh_header()
        self._start_next_conversion()

    def _on_row_double_clicked(self, index: object) -> None:
        """Affiche le fichier d'une piste prête, ou relance une piste en échec.

        Args:
            index: Index Qt de la ligne double-cliquée.
        """
        item = self._model.item_at(index.row())
        if item.status == "done":
            self._on_row_action(item.item_id, "reveal")
        elif item.status in {"failed", "cancelled"}:
            self._on_row_action(item.item_id, "retry")

    def _show_row_menu(self, position: object) -> None:
        """Ouvre le menu contextuel d'une ligne.

        Args:
            position: Position du clic droit dans la vue.
        """
        index = self.setlist_view.indexAt(position)
        if not index.isValid():
            return
        item = self._model.item_at(index.row())
        menu = QMenu(self)
        entries: list[tuple[str, str]] = {
            "pending": [("Retirer de la setlist", "remove")],
            "active": [("Annuler la conversion", "cancel")],
            "done": [("Afficher le fichier", "reveal"), ("Retirer de la setlist", "remove")],
            "failed": [("Relancer", "retry"), ("Retirer de la setlist", "remove")],
            "cancelled": [("Relancer", "retry"), ("Retirer de la setlist", "remove")],
        }[item.status]
        for label, action_name in entries:
            action = QAction(label, menu)
            action.triggered.connect(
                lambda checked=False, name=action_name: self._on_row_action(item.item_id, name)
            )
            menu.addAction(action)
        if item.error_message:
            menu.addSeparator()
            copy_action = QAction("Copier le message d'erreur", menu)
            copy_action.triggered.connect(
                lambda: QGuiApplication.clipboard().setText(item.error_message or "")
            )
            menu.addAction(copy_action)
        menu.exec(self.setlist_view.viewport().mapToGlobal(position))

    def _clear_finished(self) -> None:
        """Retire de la setlist les pistes prêtes et annulées."""
        removed_count = self._queue.clear_finished()
        self._model.reload()
        self._refresh_header()
        self._show_feedback(
            f"{removed_count} ligne{'s' if removed_count > 1 else ''} retirée"
            f"{'s' if removed_count > 1 else ''}."
        )

    def _reveal_file(self, file_path: Path) -> None:
        """Affiche un MP3 dans l'Explorateur, sélectionné.

        Args:
            file_path: Fichier à afficher.
        """
        if not file_path.exists():
            self._show_feedback(f"Fichier introuvable : {file_path}", problem=True)
            return
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{file_path}"])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(file_path.parent)))

    def _bring_to_front(self) -> None:
        """Ramène la fenêtre au premier plan."""
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------------ mise à jour de yt-dlp

    def _start_update(self) -> None:
        """Lance la mise à jour de yt-dlp en arrière-plan."""
        if self._update_thread is not None:
            return
        thread = UpdateThread()
        thread.succeeded.connect(self._on_update_succeeded)
        thread.failed.connect(self._on_update_failed)
        thread.finished.connect(self._on_update_thread_finished)
        self._update_thread = thread
        self.update_button.setEnabled(False)
        self.update_button.setText("Mise à jour de yt-dlp…")
        logger.info("Mise à jour de yt-dlp lancée")
        thread.start()

    def _on_update_succeeded(self, new_version: str) -> None:
        """Signale la fin de la mise à jour.

        Args:
            new_version: Version de yt-dlp désormais installée.
        """
        self.update_button.setText(f"yt-dlp {new_version} · relancer l'app")
        logger.info("yt-dlp %s installé : relance l'application pour l'utiliser", new_version)

    def _on_update_failed(self, message: str) -> None:
        """Signale l'échec de la mise à jour.

        Args:
            message: Message d'erreur lisible.
        """
        self.update_button.setText(f"yt-dlp {installed_ytdlp_version()}")
        logger.error("Mise à jour de yt-dlp impossible : %s", message)

    def _on_update_thread_finished(self) -> None:
        """Libère le fil de mise à jour."""
        if self._update_thread is not None:
            self._update_thread.deleteLater()
        self._update_thread = None
        self.update_button.setEnabled(True)

    # ------------------------------------------------------------------ fermeture

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Demande confirmation si une conversion tourne, puis arrête proprement les fils.

        Args:
            event: Événement de fermeture transmis par Qt.
        """
        if self._conversion_thread is not None and self.isVisible():
            answer = QMessageBox.question(
                self,
                "Conversion en cours",
                "Une conversion est en cours. Quitter l'interrompra.",
                QMessageBox.StandardButton.Close | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Close:
                event.ignore()
                return
        self._save_settings()
        self._settings.setValue(SETTING_GEOMETRY, self.saveGeometry())
        if self._conversion_thread is not None:
            self._conversion_thread.request_cancel()
            self._conversion_thread.wait()
        self._metadata_thread.stop()
        self._metadata_thread.wait(5000)
        if self._update_thread is not None:
            self._update_thread.wait()
        self.tray_icon.hide()
        super().closeEvent(event)
