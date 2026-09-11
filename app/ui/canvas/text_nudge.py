"""Time-based keyboard movement, committed once when the keys are released."""
import math

from PySide6.QtCore import QObject, QTimer, QElapsedTimer, QPointF, Qt
from .text_item import TextBlockState


class TextNudgeController(QObject):
    DIRECTIONS = {
        Qt.Key_Left: QPointF(-1, 0), Qt.Key_Right: QPointF(1, 0),
        Qt.Key_Up: QPointF(0, -1), Qt.Key_Down: QPointF(0, 1),
    }

    def __init__(self, viewer):
        super().__init__(viewer)
        self.viewer = viewer
        self.keys = set()
        self.states = {}
        self.fast = False
        self.clock = QElapsedTimer()
        self.last_time = 0.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.tick)

    def press(self, event):
        if event.key() == Qt.Key_Shift and self.keys:
            self.fast = True
            return True
        if event.key() not in self.DIRECTIONS:
            self.finish()
            return False
        selected = self.viewer.get_selected_text_items()
        if (not selected or any(item.editing_mode for item in selected)
                or event.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)):
            self.finish()
            return False
        if event.isAutoRepeat():
            return bool(self.keys)
        if not self.keys:
            self.states = {item: TextBlockState.from_item(item) for item in selected}
            self.clock.start()
            self.last_time = 0.0
        self.fast = bool(event.modifiers() & Qt.ShiftModifier)
        if event.key() not in self.keys:
            self.keys.add(event.key())
            self.move(self.DIRECTIONS[event.key()] * (10 if self.fast else 2))
        self.timer.start()
        return True

    def release(self, event):
        if event.key() == Qt.Key_Shift and self.keys:
            self.fast = False
            return True
        if event.key() not in self.keys:
            return False
        if not event.isAutoRepeat():
            self.keys.discard(event.key())
            if not self.keys:
                self.finish()
        return True

    def tick(self):
        if (not self.keys or set(self.viewer.get_selected_text_items()) != set(self.states)
                or any(item.editing_mode for item in self.states)):
            self.finish()
            return
        now = self.clock.elapsed() / 1000.0
        self.advance(now)

    def advance(self, now):
        # A short tap remains a precise 2px step. Holding does not depend on
        # Windows' initial keyboard repeat delay or repeat frequency.
        elapsed = min(0.05, max(0.0, now - max(0.12, self.last_time)))
        self.last_time = now
        direction = sum((self.DIRECTIONS[key] for key in self.keys), QPointF())
        length = math.hypot(direction.x(), direction.y())
        if elapsed and length:
            speed = 600.0 if self.fast else min(180.0, 100.0 + 80.0 * now)
            self.move(direction * (speed * elapsed / length))

    def move(self, delta):
        for item in self.states:
            origin = item.mapToScene(QPointF())
            item.move_item(item.mapFromScene(origin + delta), QPointF())

    def finish(self):
        self.timer.stop()
        self.keys.clear()
        states, self.states = self.states, {}
        for item, old in states.items():
            try:
                if item.scene() is not self.viewer.scene():
                    continue
                new = TextBlockState.from_item(item)
                if old != new:
                    item.change_undo.emit(old, new)
            except RuntimeError:
                continue
