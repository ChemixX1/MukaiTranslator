import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6 import QtCore, QtGui, QtWidgets
from app.ui.canvas.image_viewer import ImageViewer


class ImageViewerZoomTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_bottom_of_tall_strip_is_rendered_at_high_zoom(self):
        viewer = ImageViewer(None)
        viewer.resize(400, 400)
        pixmap = QtGui.QPixmap(200, 40000)
        pixmap.fill(QtGui.QColor('#e83060'))
        viewer.setPhoto(pixmap, fit=False)
        viewer.show()
        for zoom in (0.1, 1, 4, 12):
            with self.subTest(zoom=zoom):
                viewer.setTransform(QtGui.QTransform.fromScale(zoom, zoom))
                viewer.centerOn(100, 39800)
                viewer.verticalScrollBar().setValue(viewer.verticalScrollBar().maximum())
                self.app.processEvents()
                screenshot = viewer.viewport().grab().toImage()
                self.assertEqual(screenshot.pixelColor(screenshot.width() // 2,
                                                       screenshot.height() - 10).name(), '#e83060')
        viewer.close()

    def test_loading_taller_photo_without_fit_updates_scroll_bounds(self):
        viewer = ImageViewer(None)
        viewer.setPhoto(QtGui.QPixmap(200, 500))
        viewer.setPhoto(QtGui.QPixmap(200, 40000), fit=False)
        self.assertEqual(viewer.sceneRect().bottom(), 40000)
        self.assertEqual(viewer.scene().sceneRect().bottom(), 40000)

    def test_webtoon_scroll_bounds_follow_actual_page_height(self):
        viewer = ImageViewer(None)
        layout = viewer.webtoon_manager.layout_manager
        layout.image_heights = [1000, 1000]
        layout.image_positions = [100, 1100]
        layout.total_height = 2100
        layout.webtoon_width = 800
        viewer.setSceneRect(0, 0, 800, 2100)
        layout.adjust_layout_for_actual_size(1, 20000)
        self.assertEqual(viewer.sceneRect().bottom(), 21100)
        self.assertEqual(viewer.sceneRect(), viewer.scene().sceneRect())


if __name__ == '__main__':
    unittest.main()
