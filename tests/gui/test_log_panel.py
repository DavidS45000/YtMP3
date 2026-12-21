"""Tests du journal en direct."""

import logging
from collections.abc import Iterator
from datetime import datetime

import pytest
from PySide6.QtWidgets import QApplication

from youtubemp3.gui import theme
from youtubemp3.gui.log_bridge import LogEntry
from youtubemp3.gui.log_panel import LogPanel, format_log_line


def make_entry(message: str, level: int = logging.INFO, technical: bool = False) -> LogEntry:
    """Construit une ligne de journal datée de midi.

    Args:
        message: Texte de la ligne.
        level: Niveau `logging`.
        technical: Si la ligne vient de la sortie brute de yt-dlp.

    Returns:
        Ligne de journal.
    """
    return LogEntry(datetime(2026, 12, 21, 12, 0, 0), level, message, technical)


@pytest.fixture
def panel(application: QApplication) -> Iterator[LogPanel]:
    """Fournit un panneau de journal replié.

    Args:
        application: Application Qt, requise avant tout widget.

    Yields:
        Panneau neuf.
    """
    log_panel = LogPanel()
    yield log_panel
    log_panel.close()


def test_summary_line_ignores_technical_output(panel: LogPanel) -> None:
    """Vérifie que la ligne repliée montre le dernier message lisible, pas la sortie brute."""
    panel.append(make_entry("Ajouté : lien"))
    panel.append(make_entry("[download] 12.0%", technical=True))

    assert panel.last_message_label.text() == "12:00:00 · Ajouté : lien"


def test_dot_shows_problem_then_busy(panel: LogPanel) -> None:
    """Vérifie la pastille : rose sur problème, jaune en cours une fois le problème passé."""
    panel.set_busy(True)
    panel.append(make_entry("Échec : titre", level=logging.WARNING))
    color_on_problem = panel.status_dot.color
    panel.append(make_entry("Ajouté : lien"))

    assert color_on_problem == theme.TAPE_PINK
    assert panel.status_dot.color == theme.TAPE_YELLOW


def test_expanded_log_filters_technical_lines(panel: LogPanel) -> None:
    """Vérifie que le détail technique n'apparaît qu'à la demande, y compris rétroactivement."""
    panel.append(make_entry("Ajouté : lien"))
    panel.append(make_entry("[download] 12.0%", technical=True))

    panel.toggle_expanded()
    readable_lines = panel.visible_lines()
    panel.technical_switch.setChecked(True)
    panel.append(make_entry("[download] 50.0%", technical=True))

    assert panel.expanded
    assert readable_lines == ["12:00:00  Ajouté : lien"]
    assert len(panel.visible_lines()) == 3


def test_collapse_hides_log(panel: LogPanel) -> None:
    """Vérifie qu'un second clic replie le journal."""
    panel.toggle_expanded()
    panel.toggle_expanded()

    assert not panel.expanded


def test_format_log_line_escapes_html() -> None:
    """Vérifie qu'un message contenant du balisage est affiché tel quel."""
    line = format_log_line(make_entry("<b>titre</b> & co"))

    assert "&lt;b&gt;titre&lt;/b&gt; &amp; co" in line
    assert theme.STAGE_TEXT in line


def test_format_log_line_colors_problems() -> None:
    """Vérifie que les avertissements et erreurs ressortent en rose."""
    assert theme.TAPE_PINK in format_log_line(make_entry("Échec", level=logging.ERROR))
