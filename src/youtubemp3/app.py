"""Démarrage de l'application : journalisation, thème, préférences, fenêtre principale."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths
from PySide6.QtWidgets import QApplication

from youtubemp3.config import APPLICATION_NAME, ORGANIZATION_NAME
from youtubemp3.gui import theme
from youtubemp3.gui.log_bridge import LogBridge, QtLogHandler
from youtubemp3.gui.main_window import MainWindow

LOG_FILE_NAME = "youtubemp3.log"
LOG_FILE_MAX_BYTES = 2_000_000
LOG_FILE_BACKUP_COUNT = 3
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s : %(message)s"


def configure_logging(log_directory: Path, log_bridge: LogBridge | None = None) -> Path:
    """Journalise dans un fichier tournant et, si fourni, vers le journal de l'interface.

    Les messages de l'application, sortie brute de yt-dlp comprise, sont conservés dès le
    niveau DEBUG ; les bibliothèques tierces à partir de INFO.

    Args:
        log_directory: Dossier du journal, créé s'il n'existe pas.
        log_bridge: Relais vers le journal affiché dans la fenêtre.

    Returns:
        Chemin du fichier journal.
    """
    log_directory.mkdir(parents=True, exist_ok=True)
    log_file = log_directory / LOG_FILE_NAME
    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=LOG_FILE_MAX_BYTES,
        backupCount=LOG_FILE_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    handlers: list[logging.Handler] = [file_handler]
    if log_bridge is not None:
        handlers.append(QtLogHandler(log_bridge))
    logging.basicConfig(level=logging.INFO, handlers=handlers, force=True)
    logging.getLogger("youtubemp3").setLevel(logging.DEBUG)
    return log_file


def main() -> None:
    """Lance l'application desktop et rend la main à sa fermeture.

    Raises:
        SystemExit: Toujours, avec le code de sortie de la boucle Qt.
    """
    application = QApplication(sys.argv)
    application.setOrganizationName(ORGANIZATION_NAME)
    application.setApplicationName(APPLICATION_NAME)
    application.setStyle("Fusion")
    theme.load_fonts()
    application.setStyleSheet(theme.build_stylesheet())

    log_bridge = LogBridge()
    log_directory = Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    )
    log_file = configure_logging(log_directory, log_bridge)
    logging.getLogger(__name__).info("Démarrage, journal : %s", log_file)

    window = MainWindow(QSettings(), log_bridge)
    window.show()
    sys.exit(application.exec())
