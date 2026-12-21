"""Démarrage de l'application : journalisation, préférences, fenêtre principale."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths
from PySide6.QtWidgets import QApplication

from youtubemp3.config import APPLICATION_NAME, ORGANIZATION_NAME
from youtubemp3.gui.main_window import MainWindow

LOG_FILE_NAME = "youtubemp3.log"
LOG_FILE_MAX_BYTES = 1_000_000
LOG_FILE_BACKUP_COUNT = 3


def configure_logging(log_directory: Path) -> Path:
    """Journalise dans un fichier tournant, seul diagnostic possible sans console.

    Args:
        log_directory: Dossier du journal, créé s'il n'existe pas.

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
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s : %(message)s",
        handlers=[file_handler],
        force=True,
    )
    return log_file


def main() -> None:
    """Lance l'application desktop et rend la main à sa fermeture.

    Raises:
        SystemExit: Toujours, avec le code de sortie de la boucle Qt.
    """
    application = QApplication(sys.argv)
    application.setOrganizationName(ORGANIZATION_NAME)
    application.setApplicationName(APPLICATION_NAME)

    log_directory = Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    )
    log_file = configure_logging(log_directory)
    logging.getLogger(__name__).info("Démarrage, journal : %s", log_file)

    window = MainWindow(QSettings())
    window.show()
    sys.exit(application.exec())
