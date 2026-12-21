"""Configuration des tests d'interface : Qt sans affichage, application et préférences."""

import os
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from youtubemp3.gui import theme

# Lu par Qt à la création de l'application, pas à l'import : fenêtres rendues hors écran.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def application() -> QApplication:
    """Fournit l'application Qt, unique pour toute la session de tests.

    Returns:
        L'instance `QApplication`, créée si besoin, polices de l'application chargées.
    """
    qt_application = QApplication.instance() or QApplication([])
    theme.load_fonts()
    return qt_application


@pytest.fixture
def settings(tmp_path: Path) -> QSettings:
    """Fournit des préférences isolées dans un fichier INI temporaire.

    Args:
        tmp_path: Dossier temporaire du test.

    Returns:
        Stockage de préférences vide.
    """
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
