"""A wrapping toolbar layout with normal Qt height-for-width negotiation."""
from PySide6 import QtCore, QtWidgets


class WrappingToolbar(QtWidgets.QFrame):
    """Keep wrapped rows visible even when hosted inside a QSplitter."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._height_pending = False
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Fixed)

    def event(self, event):
        result = super().event(event)
        if event.type() in (QtCore.QEvent.Resize, QtCore.QEvent.LayoutRequest, QtCore.QEvent.Show):
            if not self._height_pending:
                self._height_pending = True
                QtCore.QTimer.singleShot(0, self._update_height)
        return result

    def _update_height(self):
        self._height_pending = False
        if self.layout():
            height = max(42, self.layout().heightForWidth(self.width()))
            if self.minimumHeight() != height or self.maximumHeight() != height:
                self.setFixedHeight(height)


class ResponsiveFlowLayout(QtWidgets.QLayout):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._items = []
        self._right_start = None
        self.setSpacing(4)

    def addItem(self, item):
        self._items.append(item)
        self.invalidate()

    def addWidget(self, widget, stretch=0, alignment=QtCore.Qt.AlignmentFlag(0)):
        self.addChildWidget(widget)
        self.addItem(QtWidgets.QWidgetItem(widget))

    def addStretch(self, stretch=0):
        # A flexible gap separates the left controls from the right group.
        # On a narrow window the right group wraps onto right-aligned rows.
        self._right_start = len(self._items)
        self.invalidate()

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return QtCore.Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._layout(QtCore.QRect(0, 0, width, 0), False)

    def minimumSize(self):
        size = QtCore.QSize()
        for item in self._items:
            if not item.isEmpty():
                size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QtCore.QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def sizeHint(self):
        margins = self.contentsMargins()
        items = [item for item in self._items if not item.isEmpty()]
        width = sum(item.sizeHint().width() for item in items)
        width += max(0, len(items) - 1) * self.spacing() + margins.left() + margins.right()
        return QtCore.QSize(width, self.heightForWidth(width))

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._layout(rect, True)

    def _layout(self, rect, apply):
        margins = self.contentsMargins()
        area = rect.marginsRemoved(margins)

        def row_width(entries):
            return sum(size.width() for _, size in entries) + max(0, len(entries) - 1) * self.spacing()

        def wrap(items):
            rows, row = [], []
            for item in items:
                if item.isEmpty():
                    continue
                size = item.sizeHint().expandedTo(item.minimumSize()).boundedTo(item.maximumSize())
                if row and row_width(row) + self.spacing() + size.width() > area.width():
                    rows.append(row)
                    row = []
                row.append((item, size))
            if row:
                rows.append(row)
            return rows

        split = self._right_start
        rows = [(row, None) for row in wrap(self._items[:split])]
        if split is not None:
            right_rows = wrap(self._items[split:])
            if (rows and len(right_rows) == 1
                    and row_width(rows[-1][0]) + self.spacing() + row_width(right_rows[0]) <= area.width()):
                left = rows[-1][0]
                rows[-1] = (left + right_rows[0], len(left))
            else:
                rows.extend((row, 0) for row in right_rows)

        y = area.y()
        for row, right_start in rows:
            row_height = max(size.height() for _, size in row)
            x = area.x()
            for index, (item, size) in enumerate(row):
                if index == right_start:
                    x = area.x() + area.width() - row_width(row[index:])
                if apply:
                    item.setGeometry(QtCore.QRect(
                        QtCore.QPoint(x, y + (row_height - size.height()) // 2), size))
                x += size.width() + self.spacing()
            y += row_height + self.spacing()
        if rows:
            y -= self.spacing()
        return y - rect.y() + margins.bottom()
