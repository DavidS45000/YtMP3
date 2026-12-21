"""Tests des widgets de l'univers setlist."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from youtubemp3.gui.widgets import LinkInput, SheetFrame, ToggleSwitch


def test_toggle_switch_toggles_from_its_label(application: QApplication) -> None:
    """Vérifie qu'un clic sur le libellé bascule l'interrupteur, comme sur la piste."""
    switch = ToggleSwitch("Surveiller le presse-papiers")
    switch.resize(switch.sizeHint())
    switch.show()

    QTest.mouseClick(switch, Qt.MouseButton.LeftButton, pos=QPoint(switch.width() - 5, 10))

    assert switch.isChecked()
    assert not switch.grab().isNull()
    switch.close()


def test_link_input_forwards_pasted_block(application: QApplication) -> None:
    """Vérifie qu'un collage de plusieurs liens est transmis en entier, champ inchangé."""
    link_input = LinkInput()
    pasted_texts: list[str] = []
    link_input.linksPasted.connect(pasted_texts.append)
    block = "https://youtu.be/aaaaaaaaaaa\nhttps://youtu.be/bbbbbbbbbbb"
    QGuiApplication.clipboard().setText(block)

    QTest.keyClick(link_input, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)

    assert pasted_texts == [block]
    assert link_input.text() == ""


def test_link_input_pastes_single_link_normally(application: QApplication) -> None:
    """Vérifie qu'un lien seul est collé dans le champ, comme d'habitude."""
    link_input = LinkInput()
    pasted_texts: list[str] = []
    link_input.linksPasted.connect(pasted_texts.append)
    QGuiApplication.clipboard().setText("https://youtu.be/aaaaaaaaaaa")

    QTest.keyClick(link_input, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)

    assert pasted_texts == []
    assert link_input.text() == "https://youtu.be/aaaaaaaaaaa"


def test_sheet_frame_keeps_tapes_outside_sheet(application: QApplication) -> None:
    """Vérifie que la feuille laisse la place des bandes de gaffer et se dessine."""
    sheet = SheetFrame()
    sheet.resize(600, 400)

    sheet_rect = sheet.sheet_rect()

    assert sheet_rect.left() > 0 and sheet_rect.top() > 0
    assert sheet_rect.bottom() == 400
    assert not sheet.grab().isNull()
