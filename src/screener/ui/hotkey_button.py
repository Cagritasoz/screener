"""A button that shows the capture hotkey and records a new one: click it, then press the keys."""

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFocusEvent, QKeyEvent, QKeySequence
from PySide6.QtWidgets import QPushButton, QWidget

from screener.domain.hotkey import (
    KEYS_BY_NAME,
    NAMED_KEY_CODES,
    PRINT_SCREEN,
    Hotkey,
    Modifier,
    key_for_code,
)

# About as wide as a typical hotkey, so the row hardly moves when recording starts, and short
# enough for the smallest window.
PROMPT = "Press keys…"

# Qt calls the Windows key Meta.
QT_MODIFIERS = {
    Qt.KeyboardModifier.MetaModifier: Modifier.WIN,
    Qt.KeyboardModifier.ControlModifier: Modifier.CTRL,
    Qt.KeyboardModifier.AltModifier: Modifier.ALT,
    Qt.KeyboardModifier.ShiftModifier: Modifier.SHIFT,
}
MODIFIER_KEYS = {
    Qt.Key.Key_Meta: Modifier.WIN,
    Qt.Key.Key_Control: Modifier.CTRL,
    Qt.Key.Key_Alt: Modifier.ALT,
    Qt.Key.Key_Shift: Modifier.SHIFT,
}


def held_modifiers(event: QKeyEvent) -> frozenset[Modifier]:
    """Return which of Win, Ctrl, Alt and Shift are held after the event."""
    flags = event.modifiers()
    held = {modifier for flag, modifier in QT_MODIFIERS.items() if flags & flag}
    # For the press or release of a modifier key itself, Qt's answer depends on how the event
    # was made, so decide that key from the kind of event.
    own = MODIFIER_KEYS.get(Qt.Key(event.key()))
    if own is not None:
        if event.type() == QEvent.Type.KeyPress:
            held.add(own)
        else:
            held.discard(own)
    return frozenset(held)


class HotkeyButton(QPushButton):
    """Shows a hotkey. When clicked, it records the next combination of keys.

    Esc, a second click, or switching to another window stops recording without a change. This
    class only checks the hotkey's rules. Whether Windows accepts it is decided by the owner,
    which then shows the hotkey that is really registered.
    """

    recorded = Signal(object)
    """A valid Hotkey was pressed. Recording has stopped."""
    recording_changed = Signal(bool)
    rejected = Signal(str)
    """The pressed keys can't be a hotkey, for this reason. Recording goes on."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hotkey: Hotkey | None = None
        self._recording = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(self._on_clicked)

    @property
    def hotkey(self) -> Hotkey | None:
        """The hotkey shown when not recording, or None before the first one is shown."""
        return self._hotkey

    @property
    def is_recording(self) -> bool:
        return self._recording

    def show_hotkey(self, hotkey: Hotkey) -> None:
        """Show this hotkey from now on."""
        self._hotkey = hotkey
        if not self._recording:
            self.setText(str(hotkey))

    def start_recording(self) -> None:
        if self._recording:
            return
        self._recording = True
        self._set_recording_look(True)
        self.setText(PROMPT)
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.recording_changed.emit(True)

    def stop_recording(self) -> None:
        """Stop recording and show the previous hotkey again."""
        if not self._recording:
            return
        self._finish()
        self.setText(str(self._hotkey) if self._hotkey is not None else "")

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._recording:
            super().keyPressEvent(event)
            return
        self._record(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if not self._recording:
            super().keyReleaseEvent(event)
            return
        if event.nativeVirtualKey() == NAMED_KEY_CODES[PRINT_SCREEN]:
            # Windows takes the press of Print Screen for itself and lets apps see only the release.
            self._record(event)
        else:
            self._show_held(held_modifiers(event))

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self.stop_recording()
        super().focusOutEvent(event)

    def focusNextPrevChild(self, next: bool) -> bool:
        # While recording, Tab is a key to record, not a way to move to the next control.
        if self._recording:
            return False
        return super().focusNextPrevChild(next)

    def _on_clicked(self) -> None:
        if self._recording:
            self.stop_recording()
        else:
            self.start_recording()

    def _record(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.stop_recording()
            return
        modifiers = held_modifiers(event)
        if key in MODIFIER_KEYS or key == Qt.Key.Key_AltGr:
            self._show_held(modifiers)
            return

        name = key_for_code(event.nativeVirtualKey())
        if name is None:
            self.rejected.emit(unusable_key_reason(event))
            return
        try:
            hotkey = Hotkey(modifiers, name)
        except ValueError as error:
            self.rejected.emit(str(error))
            return

        self._finish()
        self.show_hotkey(hotkey)
        self.recorded.emit(hotkey)

    def _show_held(self, modifiers: frozenset[Modifier]) -> None:
        """Show the modifiers held so far, such as "Win+Shift+…"."""
        held = [modifier for modifier in Modifier if modifier in modifiers]
        self.setText("+".join([*held, "…"]) if held else PROMPT)

    def _finish(self) -> None:
        self._recording = False
        self._set_recording_look(False)
        self.recording_changed.emit(False)

    def _set_recording_look(self, recording: bool) -> None:
        # The style sheet colors the border with [recording="true"]. Qt only reads the property
        # again when the style is applied again.
        self.setProperty("recording", recording)
        self.style().unpolish(self)
        self.style().polish(self)


def unusable_key_reason(event: QKeyEvent) -> str:
    """Explain why a key Windows has no hotkey code for can't be used."""
    if event.modifiers() & Qt.KeyboardModifier.KeypadModifier:
        return "Keys on the number pad can't be used."
    name = QKeySequence(event.key()).toString()
    # Qt names a key by the letter it types. On a Turkish keyboard the i key is called I, but
    # for Windows only the dotless i key is I, so naming it would be confusing.
    if not name or name.casefold() in KEYS_BY_NAME:
        return "This key can't be used in a hotkey."
    return f"{name} can't be used in a hotkey."
