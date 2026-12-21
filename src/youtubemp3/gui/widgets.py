"""Widgets de l'univers setlist : interrupteur, champ de liens, feuille scotchée."""

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeyEvent, QKeySequence, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QCheckBox, QLineEdit, QVBoxLayout, QWidget

from youtubemp3.core.urls import split_youtube_links
from youtubemp3.gui import theme

TRACK_SIZE = QSize(30, 16)
TAPE_OVERHANG = 14
SHEET_TOP_OFFSET = 10


class ToggleSwitch(QCheckBox):
    """Case à cocher dessinée en interrupteur, avec son libellé à droite."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        """Construit l'interrupteur.

        Args:
            text: Libellé affiché à droite.
            parent: Widget parent.
        """
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:  # noqa: N802 — surcharge d'une méthode Qt
        """Donne la taille idéale : piste, espace et libellé.

        Returns:
            Taille du widget.
        """
        text_width = self.fontMetrics().horizontalAdvance(self.text())
        return QSize(TRACK_SIZE.width() + 10 + text_width + 4, 26)

    def hitButton(self, position: QPoint) -> bool:  # noqa: N802 — surcharge d'une méthode Qt
        """Rend tout le widget cliquable, libellé compris.

        Args:
            position: Position du clic.

        Returns:
            `True` si le clic tombe dans le widget.
        """
        return self.rect().contains(position)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Dessine la piste, le curseur et le libellé.

        Args:
            event: Événement de dessin.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(1, (self.height() - TRACK_SIZE.height()) / 2, *TRACK_SIZE.toTuple())
        checked = self.isChecked()
        track_color = theme.TAPE_GREEN if checked else "#3A3A40"
        if not self.isEnabled():
            track_color = "#2A2930"
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.qcolor(track_color))
        painter.drawRoundedRect(track, 8, 8)
        knob_x = track.right() - 14 if checked else track.left() + 2
        painter.setBrush(theme.qcolor(theme.INK if checked else theme.STAGE_TEXT))
        painter.drawEllipse(QRectF(knob_x, track.top() + 2, 12, 12))
        if self.hasFocus():
            painter.setPen(QPen(theme.qcolor(theme.TAPE_YELLOW), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(track.adjusted(-3, -3, 3, 3), 10, 10)
        painter.setPen(theme.qcolor(theme.STAGE_TEXT if self.isEnabled() else "#6C6A73"))
        text_rect = QRect(int(track.right()) + 10, 0, self.width(), self.height())
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter, self.text())
        painter.end()


class LinkInput(QLineEdit):
    """Champ de saisie des liens, qui accepte aussi le collage d'un bloc de liens.

    Un champ d'une ligne ne garde que la première ligne d'un texte collé : un collage qui
    contient plusieurs liens est donc intercepté et transmis tel quel.

    Attributes:
        linksPasted: Émis avec le texte complet d'un collage de plusieurs liens.
    """

    linksPasted = Signal(str)  # noqa: N815 — convention de nommage des signaux Qt

    def __init__(self, parent: QWidget | None = None) -> None:
        """Construit le champ.

        Args:
            parent: Widget parent.
        """
        super().__init__(parent)
        self.setObjectName("linkInput")
        self.setPlaceholderText("Colle un ou plusieurs liens YouTube, ou dépose-les sur la fenêtre")
        self.setClearButtonEnabled(True)
        # Les dépôts sont traités par la fenêtre, qui accepte aussi les blocs de liens.
        self.setAcceptDrops(False)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Intercepte le collage d'un bloc de plusieurs liens.

        Args:
            event: Événement clavier.
        """
        if event.matches(QKeySequence.StandardKey.Paste):
            pasted_text = QGuiApplication.clipboard().text()
            if len(split_youtube_links(pasted_text).links) > 1:
                self.linksPasted.emit(pasted_text)
                event.accept()
                return
        super().keyPressEvent(event)


class SheetFrame(QWidget):
    """La feuille blanche de la setlist, tenue en haut par deux bandes de gaffer.

    Les enfants sont placés dans la feuille ; les bandes débordent sur la scène.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        """Construit la feuille avec une disposition verticale vide.

        Args:
            parent: Widget parent.
        """
        super().__init__(parent)
        self.content_layout = QVBoxLayout(self)
        self.content_layout.setContentsMargins(
            TAPE_OVERHANG + 26, SHEET_TOP_OFFSET + 18, TAPE_OVERHANG + 12, 0
        )
        self.content_layout.setSpacing(6)

    def sheet_rect(self) -> QRectF:
        """Calcule le rectangle de la feuille, hors débord des bandes.

        Returns:
            Rectangle de la feuille.
        """
        return QRectF(self.rect()).adjusted(TAPE_OVERHANG, SHEET_TOP_OFFSET, -TAPE_OVERHANG, 0)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — surcharge d'une méthode Qt
        """Dessine l'ombre portée, la feuille et les deux bandes de gaffer.

        Args:
            event: Événement de dessin.
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        sheet = self.sheet_rect()
        painter.setPen(Qt.PenStyle.NoPen)
        # Ombre douce décalée vers le bas : la feuille repose sur la scène.
        for spread in range(8, 0, -1):
            painter.setBrush(theme.qcolor("#000000", 9))
            painter.drawRoundedRect(sheet.adjusted(-spread, 4 - spread / 2, spread, spread), 6, 6)
        painter.setBrush(theme.qcolor(theme.SHEET))
        painter.drawRoundedRect(sheet, 2, 2)
        for anchor, angle in (
            (QPointF(sheet.left() + 30, sheet.top()), -8.0),
            (QPointF(sheet.right() - 30, sheet.top()), 7.0),
        ):
            painter.save()
            painter.translate(anchor)
            painter.rotate(angle)
            painter.fillRect(QRectF(-48, -11, 96, 23), theme.qcolor(theme.GAFFER, 235))
            painter.restore()
        painter.end()
