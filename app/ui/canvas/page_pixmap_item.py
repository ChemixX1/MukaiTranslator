"""Page rendering that keeps raster coordinates small at high magnification."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPixmapItem


class PagePixmapItem(QGraphicsPixmapItem):
    def __init__(self, *args):
        super().__init__(*args)
        self.setShapeMode(QGraphicsPixmapItem.ShapeMode.BoundingRectShape)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemUsesExtendedStyleOption)

    def paint(self, painter, option, widget=None):
        # Drawing a complete tall strip can exceed Qt's raster coordinate
        # range after zooming. Submit only the exposed source pixels, with a
        # small overlap for smooth sampling, in a nearby coordinate system.
        pixmap = self.pixmap()
        exposed = option.exposedRect.adjusted(-1, -1, 1, 1).intersected(self.boundingRect())
        if pixmap.isNull() or exposed.isEmpty():
            return
        ratio = pixmap.devicePixelRatio()
        source = QRectF(exposed.topLeft() - self.offset(), exposed.size())
        source = QRectF(source.x() * ratio, source.y() * ratio,
                        source.width() * ratio, source.height() * ratio)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,
                              self.transformationMode() == Qt.TransformationMode.SmoothTransformation)
        painter.translate(exposed.topLeft())
        painter.drawPixmap(QRectF(0, 0, exposed.width(), exposed.height()), pixmap, source)
        painter.restore()
