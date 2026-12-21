"""Journal en direct : une ligne de résumé en pied de fenêtre, dépliable en détail."""

import html
from collections import deque

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from youtubemp3.gui import theme
from youtubemp3.gui.log_bridge import LogEntry
from youtubemp3.gui.widgets import ToggleSwitch

MAX_LOG_ENTRIES = 3000
EXPANDED_LOG_HEIGHT = 170


class StatusDot(QWidget):
    """Pastille d'activité : jaune en cours, rose sur problème, grise au repos."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Construit la pastille, grise par défaut.

        Args:
            parent: Widget parent.
        """
        super().__init__(parent)
        self.color = "#5A5862"
        self.setFixedSize(QSize(10, 10))

    def set_color(self, color: str) -> None:
        """Change la couleur de la pastille.

        Args:
            color: Couleur `#RRGGBB`.
        """
        self.color = color
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Dessine la pastille.

        Args:
            event: Événement de dessin.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.qcolor(self.color))
        painter.drawEllipse(QRectF(1, 1, 8, 8))
        painter.end()


def format_log_line(entry: LogEntry) -> str:
    """Met en forme une ligne de journal en HTML, les problèmes en rose.

    Args:
        entry: Ligne de journal.

    Returns:
        Fragment HTML d'une ligne, texte échappé.
    """
    time_text = entry.timestamp.strftime("%H:%M:%S")
    color = (
        theme.TAPE_PINK
        if entry.is_problem
        else (theme.STAGE_MUTED if entry.technical else theme.STAGE_TEXT)
    )
    return (
        f'<span style="color:#6C6A73">{time_text}</span>&nbsp;&nbsp;'
        f'<span style="color:{color}">{html.escape(entry.message)}</span>'
    )


class LogPanel(QWidget):
    """Pied de fenêtre : dernière ligne du journal, et journal complet une fois déplié.

    Attributes:
        last_message_label: Dernière ligne lisible (hors détail technique).
        toggle_button: Déplie ou replie le journal.
        technical_switch: Affiche aussi la sortie brute de yt-dlp et ffmpeg.
        log_view: Zone du journal déplié.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Construit le panneau, replié.

        Args:
            parent: Widget parent.
        """
        super().__init__(parent)
        self.setObjectName("logPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._entries: deque[LogEntry] = deque(maxlen=MAX_LOG_ENTRIES)
        self._busy = False
        self._has_problem = False

        self.status_dot = StatusDot()
        self.last_message_label = QLabel("Prêt.")
        self.last_message_label.setObjectName("footerText")
        self.last_message_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.technical_switch = ToggleSwitch("Détail technique")
        self.technical_switch.setVisible(False)
        self.technical_switch.toggled.connect(self._rebuild_view)
        self.toggle_button = QPushButton("Journal")
        self.toggle_button.setObjectName("footerButton")
        self.toggle_button.setIcon(theme.icon("chevron-up", theme.STAGE_TEXT, 16))
        self.toggle_button.setToolTip("Afficher le journal complet")
        self.toggle_button.clicked.connect(self.toggle_expanded)

        self.header_layout = QHBoxLayout()
        self.header_layout.setContentsMargins(24, 10, 24, 10)
        self.header_layout.setSpacing(12)
        self.header_layout.addWidget(self.status_dot)
        self.header_layout.addWidget(self.last_message_label, stretch=1)
        self.header_layout.addWidget(self.technical_switch)
        self.header_layout.addWidget(self.toggle_button)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("logView")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(MAX_LOG_ENTRIES)
        self.log_view.setFixedHeight(EXPANDED_LOG_HEIGHT)
        self.log_view.setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(self.header_layout)
        layout.addWidget(self.log_view)

    @property
    def expanded(self) -> bool:
        """Indique si le journal complet est affiché.

        Returns:
            `True` si le journal est déplié.
        """
        return not self.log_view.isHidden()

    def add_trailing_widget(self, widget: QWidget) -> None:
        """Ajoute un widget à droite de la barre du journal.

        Args:
            widget: Widget à ajouter, par exemple un bouton.
        """
        self.header_layout.addWidget(widget)

    def append(self, entry: LogEntry) -> None:
        """Ajoute une ligne au journal.

        Args:
            entry: Ligne reçue du relais de journalisation.
        """
        self._entries.append(entry)
        if not entry.technical:
            self.last_message_label.setText(f"{entry.timestamp:%H:%M:%S} · {entry.message}")
            self.last_message_label.setToolTip(entry.message)
            self._has_problem = entry.is_problem
            self._refresh_dot()
        if self.expanded and (self.technical_switch.isChecked() or not entry.technical):
            self.log_view.appendHtml(format_log_line(entry))

    def set_busy(self, busy: bool) -> None:
        """Indique si une conversion est en cours, pour la couleur de la pastille.

        Args:
            busy: `True` pendant une conversion.
        """
        self._busy = busy
        self._refresh_dot()

    def toggle_expanded(self) -> None:
        """Déplie ou replie le journal complet."""
        expanding = not self.expanded
        self.log_view.setVisible(expanding)
        self.technical_switch.setVisible(expanding)
        self.toggle_button.setIcon(
            theme.icon("chevron-down" if expanding else "chevron-up", theme.STAGE_TEXT, 16)
        )
        self.toggle_button.setToolTip(
            "Replier le journal" if expanding else "Afficher le journal complet"
        )
        if expanding:
            self._rebuild_view()

    def visible_lines(self) -> list[str]:
        """Donne le texte des lignes affichées dans le journal déplié.

        Returns:
            Lignes du journal, sans mise en forme.
        """
        return self.log_view.toPlainText().splitlines()

    def _rebuild_view(self) -> None:
        """Réécrit le journal déplié selon le filtre de détail technique."""
        show_technical = self.technical_switch.isChecked()
        lines = [
            format_log_line(entry)
            for entry in self._entries
            if show_technical or not entry.technical
        ]
        self.log_view.clear()
        if lines:
            self.log_view.appendHtml("<br>".join(lines))
        self.log_view.verticalScrollBar().setValue(self.log_view.verticalScrollBar().maximum())

    def _refresh_dot(self) -> None:
        """Met la pastille à la couleur de l'état courant."""
        if self._has_problem:
            self.status_dot.set_color(theme.TAPE_PINK)
        elif self._busy:
            self.status_dot.set_color(theme.TAPE_YELLOW)
        else:
            self.status_dot.set_color("#5A5862")
