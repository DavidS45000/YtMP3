"""Fenêtre principale : saisie du lien, réglages, suivi de la conversion."""

import logging
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtGui import QCloseEvent, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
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
from youtubemp3.core.progress import (
    ProgressUpdate,
    describe_progress,
    describe_result,
    overall_fraction,
)
from youtubemp3.core.urls import InvalidYoutubeUrlError, YoutubeLink, parse_youtube_url
from youtubemp3.gui.workers import ConversionThread, UpdateThread
from youtubemp3.io.updater import installed_ytdlp_version

logger = logging.getLogger(__name__)

SETTING_OUTPUT_DIRECTORY = "output_directory"
SETTING_BITRATE = "bitrate_kbps"
PROGRESS_BAR_MAXIMUM = 1000


class MainWindow(QMainWindow):
    """Fenêtre unique de l'application.

    Attributes:
        url_input: Champ de saisie du lien YouTube.
        playlist_checkbox: Case « toute la playlist », active seulement pour un lien de playlist.
        convert_button: Lance la conversion.
        cancel_button: Interrompt la conversion en cours.
        status_label: Ligne d'état sous la barre de progression.
        produced_files_list: MP3 produits pendant la session ; double-clic pour les afficher.
    """

    def __init__(self, settings: QSettings) -> None:
        """Construit la fenêtre et restaure les préférences enregistrées.

        Args:
            settings: Stockage persistant des préférences (dossier de sortie, débit).
        """
        super().__init__()
        self._settings = settings
        self._current_link: YoutubeLink | None = None
        self._conversion_thread: ConversionThread | None = None
        self._update_thread: UpdateThread | None = None

        self.setWindowTitle(APPLICATION_NAME)
        self.setMinimumWidth(620)
        self._build_widgets()
        self._restore_settings()
        self._prefill_from_clipboard()
        self._refresh_link_state()

    def _build_widgets(self) -> None:
        """Crée les widgets, leur disposition et leurs connexions."""
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.url_input.setClearButtonEnabled(True)
        self.url_input.textChanged.connect(self._refresh_link_state)
        self.url_input.returnPressed.connect(self._start_conversion)
        paste_button = QPushButton("Coller")
        paste_button.clicked.connect(self._paste_from_clipboard)
        url_row = QHBoxLayout()
        url_row.addWidget(self.url_input, stretch=1)
        url_row.addWidget(paste_button)

        self.url_feedback_label = QLabel()
        self.url_feedback_label.setStyleSheet("color: palette(placeholder-text);")
        self.playlist_checkbox = QCheckBox("Convertir toute la playlist")

        self.output_directory_input = QLineEdit()
        self.output_directory_input.setReadOnly(True)
        browse_button = QPushButton("Parcourir…")
        browse_button.clicked.connect(self._choose_output_directory)
        open_directory_button = QPushButton("Ouvrir")
        open_directory_button.clicked.connect(self._open_output_directory)
        directory_row = QHBoxLayout()
        directory_row.addWidget(self.output_directory_input, stretch=1)
        directory_row.addWidget(browse_button)
        directory_row.addWidget(open_directory_button)

        self.bitrate_combo = QComboBox()
        for bitrate_kbps in AUDIO_BITRATES_KBPS:
            self.bitrate_combo.addItem(f"{bitrate_kbps} kbit/s", userData=bitrate_kbps)

        form = QFormLayout()
        form.addRow("Lien YouTube", url_row)
        form.addRow("", self.url_feedback_label)
        form.addRow("", self.playlist_checkbox)
        form.addRow("Dossier", directory_row)
        form.addRow("Qualité MP3", self.bitrate_combo)

        self.convert_button = QPushButton("Convertir en MP3")
        self.convert_button.setDefault(True)
        self.convert_button.clicked.connect(self._start_conversion)
        self.cancel_button = QPushButton("Annuler")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_conversion)
        action_row = QHBoxLayout()
        action_row.addStretch(1)
        action_row.addWidget(self.cancel_button)
        action_row.addWidget(self.convert_button)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, PROGRESS_BAR_MAXIMUM)
        self.progress_bar.setTextVisible(False)
        self.status_label = QLabel("Prêt.")
        self.status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status_label.setWordWrap(True)

        self.produced_files_list = QListWidget()
        self.produced_files_list.setToolTip("Double-clic : afficher le fichier dans l'Explorateur")
        self.produced_files_list.itemDoubleClicked.connect(self._reveal_produced_file)

        self.version_label = QLabel(f"yt-dlp {installed_ytdlp_version()}")
        self.version_label.setStyleSheet("color: palette(placeholder-text);")
        self.update_button = QPushButton("Mettre à jour yt-dlp")
        self.update_button.setToolTip("À faire si YouTube refuse des vidéos qui marchaient avant.")
        self.update_button.clicked.connect(self._start_update)
        footer_row = QHBoxLayout()
        footer_row.addWidget(self.version_label)
        footer_row.addStretch(1)
        footer_row.addWidget(self.update_button)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addLayout(action_row)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.status_label)
        layout.addWidget(QLabel("Fichiers produits"))
        layout.addWidget(self.produced_files_list, stretch=1)
        layout.addLayout(footer_row)
        central_widget = QWidget()
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

    def _restore_settings(self) -> None:
        """Recharge le dossier de sortie et le débit choisis lors de la dernière session."""
        saved_directory = self._settings.value(SETTING_OUTPUT_DIRECTORY, "", type=str)
        self._set_output_directory(Path(saved_directory or DEFAULT_OUTPUT_DIRECTORY))
        saved_bitrate = self._settings.value(SETTING_BITRATE, DEFAULT_BITRATE_KBPS, type=int)
        bitrate_index = self.bitrate_combo.findData(saved_bitrate)
        if bitrate_index < 0:
            bitrate_index = self.bitrate_combo.findData(DEFAULT_BITRATE_KBPS)
        self.bitrate_combo.setCurrentIndex(bitrate_index)

    def _save_settings(self) -> None:
        """Enregistre le dossier de sortie et le débit courants."""
        self._settings.setValue(SETTING_OUTPUT_DIRECTORY, str(self._output_directory))
        self._settings.setValue(SETTING_BITRATE, self.bitrate_combo.currentData())

    def _set_output_directory(self, directory: Path) -> None:
        """Change le dossier de sortie affiché et utilisé.

        Args:
            directory: Nouveau dossier de sortie.
        """
        self._output_directory = directory
        self.output_directory_input.setText(str(directory))

    def _prefill_from_clipboard(self) -> None:
        """Préremplit le lien si le presse-papiers contient un lien YouTube valide."""
        clipboard_text = QGuiApplication.clipboard().text().strip()
        try:
            parse_youtube_url(clipboard_text)
        except InvalidYoutubeUrlError:
            return
        self.url_input.setText(clipboard_text)

    def _paste_from_clipboard(self) -> None:
        """Remplace le lien saisi par le contenu du presse-papiers."""
        self.url_input.setText(QGuiApplication.clipboard().text().strip())

    def _refresh_link_state(self) -> None:
        """Analyse le lien saisi et met à jour les retours et boutons qui en dépendent."""
        text = self.url_input.text()
        try:
            self._current_link = parse_youtube_url(text)
        except InvalidYoutubeUrlError as error:
            self._current_link = None
            self.url_feedback_label.setText("" if not text.strip() else str(error))
        else:
            self.url_feedback_label.setText(self._describe_link(self._current_link))

        has_playlist = self._current_link is not None and self._current_link.has_playlist
        playlist_only = has_playlist and self._current_link.video_id is None
        self.playlist_checkbox.setVisible(has_playlist and not playlist_only)
        self.convert_button.setEnabled(
            self._current_link is not None and self._conversion_thread is None
        )

    @staticmethod
    def _describe_link(link: YoutubeLink) -> str:
        """Rédige le retour affiché sous un lien valide.

        Args:
            link: Lien analysé.

        Returns:
            Phrase décrivant ce que le lien désigne.
        """
        if link.video_id is None:
            return "Playlist : toutes ses vidéos seront converties."
        if link.has_playlist:
            return "Vidéo issue d'une playlist."
        return "Vidéo."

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

    def _start_conversion(self) -> None:
        """Lance la conversion du lien saisi avec les réglages courants."""
        if self._current_link is None or self._conversion_thread is not None:
            return
        self._save_settings()
        request = ConversionRequest(
            link=self._current_link,
            output_directory=self._output_directory,
            bitrate_kbps=self.bitrate_combo.currentData(),
            include_playlist=self.playlist_checkbox.isChecked(),
        )
        thread = ConversionThread(request)
        thread.progressed.connect(self._show_progress)
        thread.succeeded.connect(self._on_conversion_succeeded)
        thread.failed.connect(self._on_conversion_failed)
        thread.cancelled.connect(self._on_conversion_cancelled)
        thread.finished.connect(self._on_conversion_thread_finished)
        self._conversion_thread = thread

        self._set_busy(True)
        self.progress_bar.setRange(0, 0)
        self.status_label.setText("Analyse du lien…")
        thread.start()

    def _cancel_conversion(self) -> None:
        """Demande l'arrêt de la conversion en cours."""
        if self._conversion_thread is not None:
            self._conversion_thread.request_cancel()
            self.cancel_button.setEnabled(False)
            self.status_label.setText("Annulation…")

    def _show_progress(self, update: ProgressUpdate) -> None:
        """Affiche un état d'avancement reçu du fil de conversion.

        Args:
            update: État d'avancement.
        """
        fraction = overall_fraction(update)
        if fraction is None:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, PROGRESS_BAR_MAXIMUM)
            self.progress_bar.setValue(round(fraction * PROGRESS_BAR_MAXIMUM))
        self.status_label.setText(describe_progress(update))

    def _on_conversion_succeeded(self, produced_files: list[Path]) -> None:
        """Affiche le résultat d'une conversion réussie.

        Args:
            produced_files: MP3 produits.
        """
        for file_path in produced_files:
            item = QListWidgetItem(file_path.name)
            item.setData(Qt.ItemDataRole.UserRole, str(file_path))
            item.setToolTip(str(file_path))
            self.produced_files_list.insertItem(0, item)
        self.status_label.setText(describe_result(produced_files))
        self.progress_bar.setValue(PROGRESS_BAR_MAXIMUM)
        self.url_input.clear()
        QGuiApplication.alert(self)

    def _on_conversion_failed(self, message: str) -> None:
        """Signale l'échec d'une conversion.

        Args:
            message: Message d'erreur lisible.
        """
        self.status_label.setText(f"Échec : {message}")
        self.progress_bar.setValue(0)
        QMessageBox.warning(
            self,
            "Conversion impossible",
            f"{message}\n\nSi YouTube refusait déjà des vidéos qui marchaient avant, "
            "essayez « Mettre à jour yt-dlp ».",
        )

    def _on_conversion_cancelled(self) -> None:
        """Signale l'arrêt d'une conversion à la demande de l'utilisateur."""
        self.status_label.setText("Conversion annulée.")
        self.progress_bar.setValue(0)

    def _on_conversion_thread_finished(self) -> None:
        """Libère le fil de conversion et réactive la saisie."""
        if self._conversion_thread is not None:
            self._conversion_thread.deleteLater()
        self._conversion_thread = None
        self.progress_bar.setRange(0, PROGRESS_BAR_MAXIMUM)
        self._set_busy(False)
        self._refresh_link_state()

    def _set_busy(self, busy: bool) -> None:
        """Bascule l'interface entre l'état « conversion en cours » et l'état de repos.

        Args:
            busy: `True` pendant une conversion.
        """
        self.convert_button.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)
        self.url_input.setReadOnly(busy)
        self.playlist_checkbox.setEnabled(not busy)
        self.bitrate_combo.setEnabled(not busy)
        self.update_button.setEnabled(not busy and self._update_thread is None)

    def _reveal_produced_file(self, item: QListWidgetItem) -> None:
        """Affiche un MP3 produit dans l'Explorateur, sélectionné.

        Args:
            item: Élément de la liste des fichiers produits.
        """
        file_path = Path(item.data(Qt.ItemDataRole.UserRole))
        if not file_path.exists():
            self.status_label.setText(f"Fichier introuvable : {file_path}")
            return
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{file_path}"])
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(file_path.parent)))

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
        self.version_label.setText("Mise à jour de yt-dlp en cours…")
        thread.start()

    def _on_update_succeeded(self, new_version: str) -> None:
        """Signale la fin de la mise à jour.

        Args:
            new_version: Version de yt-dlp désormais installée.
        """
        self.version_label.setText(f"yt-dlp {new_version} — relancez l'application")
        QMessageBox.information(
            self,
            "Mise à jour terminée",
            f"yt-dlp {new_version} est installé. Relancez l'application pour l'utiliser.",
        )

    def _on_update_failed(self, message: str) -> None:
        """Signale l'échec de la mise à jour.

        Args:
            message: Message d'erreur lisible.
        """
        self.version_label.setText(f"yt-dlp {installed_ytdlp_version()}")
        QMessageBox.warning(self, "Mise à jour impossible", message)

    def _on_update_thread_finished(self) -> None:
        """Libère le fil de mise à jour."""
        if self._update_thread is not None:
            self._update_thread.deleteLater()
        self._update_thread = None
        self.update_button.setEnabled(self._conversion_thread is None)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Enregistre les préférences et arrête proprement une conversion en cours.

        Args:
            event: Événement de fermeture transmis par Qt.
        """
        self._save_settings()
        if self._conversion_thread is not None:
            self._conversion_thread.request_cancel()
            self._conversion_thread.wait()
        if self._update_thread is not None:
            self._update_thread.wait()
        super().closeEvent(event)
