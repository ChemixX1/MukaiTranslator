import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtGui, QtWidgets

from app.ui.canvas.image_viewer import ImageViewer
from app.ui.canvas.text.text_item_properties import TextItemProperties
from app.ui.canvas.text_item import TextBlockState
from app.ui.commands.box import BoxesChangeCommand


class TextBoxInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self.host = QtWidgets.QWidget()
        self.viewer = ImageViewer(self.host)
        page = QtGui.QPixmap(800, 1200)
        page.fill(QtGui.QColor("white"))
        self.viewer.setPhoto(page, fit=False)

    def _styled_item(self):
        properties = TextItemProperties(
            text="Prueba",
            font_family="Arial",
            font_size=24,
            text_color=QtGui.QColor("#123456"),
            position=(100, 100),
            rotation=17,
            width=220,
            fill_style={
                "mode": "solid",
                "color": "#ff123456",
                "glow": {"enabled": True},
            },
        )
        item = self.viewer.add_text_item(properties)
        item.setSelected(True)
        return item

    def tearDown(self):
        self.viewer.text_nudge.finish()
        self.host.close()
        self.host.deleteLater()
        self.app.processEvents()

    def test_arrow_keys_move_in_scene_pixels_and_support_undo(self):
        item = self._styled_item()
        item.set_vertical_scale(1.7)
        item.setPos(100.25, 100.5)
        self.viewer.setTransform(QtGui.QTransform.fromScale(4, 4))
        stack = QtGui.QUndoStack()
        item.change_undo.connect(lambda old, new: stack.push(
            BoxesChangeCommand(self.viewer, old, new, [])))
        start = item.pos()
        for key, delta, modifier in (
            (QtCore.Qt.Key_Right, QtCore.QPointF(2, 0), QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_Down, QtCore.QPointF(0, 2), QtCore.Qt.NoModifier),
            (QtCore.Qt.Key_Left, QtCore.QPointF(-10, 0), QtCore.Qt.ShiftModifier),
            (QtCore.Qt.Key_Up, QtCore.QPointF(0, -2), QtCore.Qt.NoModifier),
        ):
            before = item.pos()
            event = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, key, modifier)
            self.viewer.keyPressEvent(event)
            self.viewer.keyReleaseEvent(QtGui.QKeyEvent(QtCore.QEvent.KeyRelease, key, modifier))
            self.assertAlmostEqual(item.x(), before.x() + delta.x())
            self.assertAlmostEqual(item.y(), before.y() + delta.y())
        while stack.canUndo():
            stack.undo()
        self.assertEqual(item.pos(), start)
        while stack.canRedo():
            stack.redo()
        self.assertAlmostEqual(item.x(), start.x() - 8)
        self.assertAlmostEqual(item.y(), start.y())

    def test_arrow_keys_leave_character_editing_to_qt(self):
        item = self._styled_item()
        item.enter_editing_mode()
        start = item.pos()
        self.viewer.keyPressEvent(QtGui.QKeyEvent(
            QtCore.QEvent.KeyPress, QtCore.Qt.Key_Left, QtCore.Qt.NoModifier))
        self.assertEqual(item.pos(), start)

    def test_mouse_selection_and_drag_keep_keyboard_nudging_available(self):
        from PySide6.QtTest import QTest
        self.host.resize(800, 700)
        self.viewer.resize(800, 700)
        self.host.show()
        self.viewer.show()
        item = self._styled_item()
        item.setRotation(0)
        self.viewer.centerOn(item.sceneBoundingRect().center())
        self.app.processEvents()
        point = self.viewer.mapFromScene(item.mapToScene(item.interaction_rect().center()))
        before = item.pos()
        QTest.mousePress(self.viewer.viewport(), QtCore.Qt.LeftButton, pos=point)
        QTest.mouseMove(self.viewer.viewport(), point + QtCore.QPoint(15, 10))
        QTest.mouseRelease(self.viewer.viewport(), QtCore.Qt.LeftButton,
                           pos=point + QtCore.QPoint(15, 10))
        self.assertEqual(item.pos(), before + QtCore.QPointF(15, 10))
        QTest.keyClick(self.viewer, QtCore.Qt.Key_Right)
        self.assertEqual(item.pos(), before + QtCore.QPointF(17, 10))

    def test_height_handles_stretch_letters_and_keep_opposite_edge_fixed(self):
        for handle in ('top', 'bottom'):
            for rotation in (0, 37, 90):
                with self.subTest(handle=handle, rotation=rotation):
                    item = self._styled_item()
                    item.setPos(350, 350)
                    item.setRotation(rotation)
                    item.setScale(1.3)
                    rect = item.interaction_rect()
                    item.setTransformOriginPoint(rect.center())
                    start = QtCore.QPointF(rect.center().x(),
                                          rect.top() if handle == 'top' else rect.bottom())
                    anchor = QtCore.QPointF(rect.center().x(),
                                           rect.bottom() if handle == 'top' else rect.top())
                    fixed = item.mapToScene(anchor)
                    old_state = TextBlockState.from_item(item)
                    self.assertEqual(self.viewer.interaction_manager.get_resize_handle(item, start), handle)
                    item.resize_handle = handle
                    item.init_resize(item.mapToScene(start))
                    target = start + QtCore.QPointF(0, rect.height() * (-0.5 if handle == 'top' else 0.5))
                    item.resize_item(item.mapToScene(target))
                    self.assertAlmostEqual(item.vertical_scale, 1.5)
                    self.assertAlmostEqual((item.mapToScene(anchor) - fixed).manhattanLength(), 0)
                    self.assertEqual(item.font_size, old_state.font_size)
                    self.assertEqual(item.textWidth(), old_state.text_width)
                    x_axis = item.mapToScene(QtCore.QPointF(1, 0)) - item.mapToScene(QtCore.QPointF())
                    y_axis = item.mapToScene(QtCore.QPointF(0, 1)) - item.mapToScene(QtCore.QPointF())
                    self.assertAlmostEqual(QtCore.QLineF(QtCore.QPointF(), x_axis).length(), 1.3)
                    self.assertAlmostEqual(QtCore.QLineF(QtCore.QPointF(), y_axis).length(), 1.95)
                    new_state = TextBlockState.from_item(item)
                    command = BoxesChangeCommand(self.viewer, old_state, new_state, [])
                    command.undo()
                    self.assertEqual(TextBlockState.from_item(item), old_state)
                    command.redo()
                    self.assertEqual(TextBlockState.from_item(item), new_state)
                    self.viewer._scene.removeItem(item)

    def test_vertical_stretch_survives_save_reload_and_export(self):
        import numpy as np
        from app.ui.canvas.save_renderer import ImageSaveRenderer
        item = self._styled_item()
        item.set_vertical_scale(2.25)
        state = TextItemProperties.from_text_item(item).to_dict()
        restored = self.viewer.add_text_item(TextItemProperties.from_dict(state))
        self.assertEqual(restored.vertical_scale, 2.25)
        self.assertEqual(restored.sceneTransform(), item.sceneTransform())
        renderer = ImageSaveRenderer(np.full((1200, 800, 3), 255, dtype=np.uint8))
        renderer.add_state_to_image({'text_items_state': [state]})
        exported = next(i for i in renderer.scene.items() if hasattr(i, 'vertical_scale'))
        self.assertEqual(exported.sceneTransform(), item.sceneTransform())

    def test_corner_resize_scales_everything_without_reflow(self):
        item = self._styled_item()
        item.setRotation(0)
        item.set_vertical_scale(1.5)
        rect = item.interaction_rect()
        old_html = item.toHtml()
        old_width = item.textWidth()
        old_state = TextBlockState.from_item(item)
        item.resize_handle = 'bottom_right'
        item.init_resize(item.mapToScene(rect.bottomRight()))
        item.resize_item(item.mapToScene(rect.bottomRight() + QtCore.QPointF(40, 20)))
        self.assertGreater(item.scale(), 1)
        self.assertEqual(item.toHtml(), old_html)
        self.assertEqual(item.textWidth(), old_width)
        self.assertEqual(item.vertical_scale, 1.5)
        new_state = TextBlockState.from_item(item)
        command = BoxesChangeCommand(self.viewer, old_state, new_state, [])
        command.undo()
        self.assertEqual(TextBlockState.from_item(item), old_state)
        command.redo()
        self.assertEqual(TextBlockState.from_item(item), new_state)

    def test_held_arrow_is_continuous_and_commits_one_undo(self):
        item = self._styled_item()
        item.setRotation(0)
        emitted = []
        item.change_undo.connect(lambda old, new: emitted.append((old, new)))
        event = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Right, QtCore.Qt.NoModifier)
        self.viewer.keyPressEvent(event)
        nudge = self.viewer.text_nudge
        last_x = item.x()
        for frame in range(9, 42):
            nudge.advance(frame * 0.016)
            self.assertGreater(item.x(), last_x)
            self.assertLess(item.x() - last_x, 5)
            last_x = item.x()
        self.assertGreater(item.x(), 150)
        self.assertEqual(emitted, [])
        repeat = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Right,
                                QtCore.Qt.NoModifier, '', True)
        self.viewer.keyPressEvent(repeat)
        self.assertEqual(item.x(), last_x)
        self.viewer.keyReleaseEvent(QtGui.QKeyEvent(
            QtCore.QEvent.KeyRelease, QtCore.Qt.Key_Right, QtCore.Qt.NoModifier))
        self.assertEqual(len(emitted), 1)
        self.assertFalse(nudge.timer.isActive())

    def test_focus_loss_finishes_keyboard_movement(self):
        self._styled_item()
        self.viewer.keyPressEvent(QtGui.QKeyEvent(
            QtCore.QEvent.KeyPress, QtCore.Qt.Key_Down, QtCore.Qt.NoModifier))
        self.viewer.focusOutEvent(QtGui.QFocusEvent(QtCore.QEvent.FocusOut))
        self.assertFalse(self.viewer.text_nudge.timer.isActive())
        self.assertFalse(self.viewer.text_nudge.states)

    def test_high_zoom_resize_is_reversible_and_does_not_relayout_text(self):
        item = self._styled_item()
        item.setPos(350, 350)
        item.set_vertical_scale(1.6)
        self.viewer.setTransform(QtGui.QTransform.fromScale(20, 20))
        changed = []
        item.document().contentsChanged.connect(lambda: changed.append(True))
        for handle in ('bottom_right', 'top', 'top_left', 'bottom'):
            rect = item.interaction_rect()
            point = {'bottom_right': rect.bottomRight(), 'top_left': rect.topLeft(),
                     'top': QtCore.QPointF(rect.center().x(), rect.top()),
                     'bottom': QtCore.QPointF(rect.center().x(), rect.bottom())}[handle]
            start = item.mapToScene(point)
            old = TextBlockState.from_item(item)
            item.resize_handle = handle
            item.init_resize(start)
            for offset in range(1, 31):
                item.resize_item(start + QtCore.QPointF(offset / 20, offset / 20))
            item.resize_item(start)
            self.assertAlmostEqual(item.scale(), old.scale)
            self.assertAlmostEqual(item.vertical_scale, old.vertical_scale)
            self.assertAlmostEqual(item.x(), old.rect[0])
            self.assertAlmostEqual(item.y(), old.rect[1])
        self.assertFalse(changed)
        self.assertEqual(item.cacheMode(), QtWidgets.QGraphicsItem.NoCache)

    def test_resize_handle_hit_area_does_not_grow_with_zoom(self):
        item = self._styled_item()
        item.setRotation(0)
        rect = item.interaction_rect()
        for zoom in (1, 12, 30):
            self.viewer.setTransform(QtGui.QTransform.fromScale(zoom, zoom))
            near = QtCore.QPointF(rect.center().x(), rect.top() - 8 / zoom)
            outside = QtCore.QPointF(rect.center().x(), rect.top() - 15 / zoom)
            self.assertEqual(self.viewer.interaction_manager.get_resize_handle(item, near), 'top')
            self.assertIsNone(self.viewer.interaction_manager.get_resize_handle(item, outside))

    def test_copy_and_paste_duplicates_the_complete_box_state(self):
        self._styled_item()
        emitted = []
        self.viewer.command_emitted.connect(emitted.append)

        copy_event = QtGui.QKeyEvent(
            QtCore.QEvent.Type.KeyPress,
            QtCore.Qt.Key.Key_C,
            QtCore.Qt.KeyboardModifier.ControlModifier,
        )
        paste_event = QtGui.QKeyEvent(
            QtCore.QEvent.Type.KeyPress,
            QtCore.Qt.Key.Key_V,
            QtCore.Qt.KeyboardModifier.ControlModifier,
        )
        self.viewer.keyPressEvent(copy_event)
        self.viewer.keyPressEvent(paste_event)

        self.assertTrue(copy_event.isAccepted())
        self.assertTrue(paste_event.isAccepted())
        self.assertEqual(len(emitted), 1)
        emitted[0].redo()

        self.assertEqual(len(self.viewer.text_items), 2)
        pasted = self.viewer.get_selected_text_items()[0]
        self.assertEqual(pasted.toPlainText(), "Prueba")
        self.assertEqual(pasted.rotation(), 17)
        self.assertTrue(pasted.get_fill_style()["glow"]["enabled"])
        self.assertEqual(pasted.pos(), QtCore.QPointF(112, 112))

        emitted[0].undo()
        self.assertEqual(len(self.viewer.text_items), 1)

    def test_dragging_a_pasted_box_does_not_move_the_original_at_high_zoom(self):
        from PySide6.QtTest import QTest
        original = self._styled_item()
        original.setRotation(0)
        original.set_vertical_scale(1.5)
        self.viewer.command_emitted.connect(lambda command: command.redo())
        self.viewer.copy_selected_text_boxes()
        self.viewer.paste_copied_text_boxes()
        pasted = self.viewer.get_selected_text_items()[0]
        self.host.resize(800, 700)
        self.viewer.resize(800, 700)
        self.host.show()
        self.viewer.setTransform(QtGui.QTransform.fromScale(12, 12))
        self.viewer.centerOn(pasted.mapToScene(pasted.interaction_rect().center()))
        self.app.processEvents()
        before_original, before_paste = original.pos(), pasted.pos()
        point = self.viewer.mapFromScene(pasted.mapToScene(pasted.interaction_rect().center()))
        QTest.mousePress(self.viewer.viewport(), QtCore.Qt.LeftButton, pos=point)
        for y in range(8, 121, 8):
            QTest.mouseMove(self.viewer.viewport(), point + QtCore.QPoint(0, y))
            self.app.processEvents()
        QTest.mouseRelease(self.viewer.viewport(), QtCore.Qt.LeftButton, pos=point + QtCore.QPoint(0, 120))
        self.assertEqual(original.pos(), before_original)
        self.assertAlmostEqual(pasted.y(), before_paste.y() + 10)
        self.assertEqual(self.viewer.get_selected_text_items(), [pasted])
        self.assertIsNone(pasted.old_state)

    def test_rotation_control_is_visible_below_and_has_a_precise_hit_area(self):
        item = self._styled_item()
        self.viewer.setTransform(QtGui.QTransform.fromScale(0.1, 0.1))
        view_scale = self.viewer.interaction_manager._text_item_view_scale(item)
        center = item.rotation_handle_center(view_scale)

        self.assertGreater(center.y(), item.interaction_rect().bottom())
        self.assertGreater(item.boundingRect().bottom(), center.y())
        self.assertFalse(item.shape().contains(center))
        self.assertTrue(
            self.viewer.interaction_manager._in_rotate_ring(
                item,
                item.mapToScene(center),
            )
        )
        outside = center + QtCore.QPointF(40.0 / view_scale, 0)
        self.assertFalse(
            self.viewer.interaction_manager._in_rotate_ring(
                item,
                item.mapToScene(outside),
            )
        )


if __name__ == "__main__":
    unittest.main()
