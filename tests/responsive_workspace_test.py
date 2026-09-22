import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6 import QtCore, QtWidgets
from app.ui.main_window.window import ComicTranslateUI


class ResponsiveWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_window_fits_laptop_portrait_and_wide_monitor(self):
        window = ComicTranslateUI()
        window.apply_theme('Black')
        window.show_main_page()
        window.central_stack.setCurrentWidget(window.image_viewer)
        window.show()
        for width, height in ((1920, 1080), (1366, 768), (1024, 768), (900, 1100), (1920, 1080)):
            with self.subTest(width=width, height=height):
                window.resize(width, height)
                for _ in range(12):
                    self.app.processEvents()
                self.assertEqual(window.size().toTuple(), (width, height))
                self.assertEqual(window.nav_rail_widget.width(), 48)
                self.assertGreater(window.image_viewer.width(), 200)
                for toolbar in (window.text_options_bar, window.workflow_toolbar):
                    layout = toolbar.layout()
                    self.assertGreaterEqual(toolbar.height(), layout.heightForWidth(toolbar.width()))
                    for index in range(layout.count()):
                        item = layout.itemAt(index)
                        if not item.isEmpty():
                            self.assertTrue(toolbar.rect().contains(item.geometry()))
                self.assertLessEqual(window.right_widget.width(), 420)
                toolbar = window.workflow_toolbar
                right_edge = toolbar.contentsRect().right() - toolbar.layout().contentsMargins().right()
                self.assertEqual(window.batch_report_button.geometry().right(), right_edge)
                for button in (
                    window.new_project_button, window.tool_browser, window.insert_button,
                    window.save_project_button, window.save_as_project_button,
                    window.save_browser, window.save_all_button, window.search_sidebar_button,
                    window.startup_nav_button, window.home_nav_button, window.settings_nav_button,
                ):
                    center = button.mapTo(window.nav_rail_widget, QtCore.QPoint(button.width() // 2, 0))
                    self.assertLessEqual(abs(center.x() - window.nav_rail_widget.width() // 2), 1)
        window.close()
        window.deleteLater()


if __name__ == '__main__':
    unittest.main()
