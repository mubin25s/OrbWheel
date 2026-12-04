"""Frameless transparent round floating radial menu UI using PySide6."""

import math
import os
import subprocess
from pathlib import Path
from typing import Optional

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QRectF,
    Qt,
    QThread,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QFileDialog, QWidget

from converters import ActionItem, get_actions_for_file, get_file_category


class ConversionWorker(QThread):
    """Runs a file conversion in a background thread so the radial UI stays responsive."""

    progress_changed = Signal(int, str)
    finished_ok = Signal(str)
    finished_err = Signal(str)

    def __init__(self, action: ActionItem, src: Path, extra_files: list[Path]) -> None:
        super().__init__()
        self.action = action
        self.src = src
        self.extra_files = extra_files

    def run(self) -> None:
        try:
            out = self.action.handler(
                self.src,
                self.extra_files,
                lambda pct, msg: self.progress_changed.emit(pct, msg),
            )
            self.finished_ok.emit(str(out))
        except Exception as exc:
            self.finished_err.emit(str(exc) or exc.__class__.__name__)


class RadialMenuWindow(QWidget):
    """Round floating radial menu anchored near the cursor for a selected file."""

    WINDOW_SIZE = 460
    HUB_RADIUS = 62
    ORBIT_RADIUS = 148
    NODE_RADIUS = 38

    def __init__(self, file_path: Path, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.file_path = file_path
        self.category = get_file_category(file_path)
        self.actions = get_actions_for_file(file_path)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setFixedSize(self.WINDOW_SIZE, self.WINDOW_SIZE)

        self._hovered_idx: int = -1
        self._hovered_control: str = ""  # "close", "open", "folder"
        self._state: str = "menu"  # "menu" | "working" | "done" | "error"
        self._progress: int = 0
        self._status_text: str = ""
        self._result_path: Optional[Path] = None
        self._error_text: str = ""
        self._worker: Optional[ConversionWorker] = None
        self._drag_offset: Optional[QPoint] = None
        self._anim_scale: float = 0.75

        self._center = QPointF(self.WINDOW_SIZE / 2, self.WINDOW_SIZE / 2)
        self._node_centers = self._compute_node_centers()

        self._position_near_cursor()
        self._start_open_animation()

    def _compute_node_centers(self) -> list[QPointF]:
        count = len(self.actions)
        if count == 0:
            return []
        centers: list[QPointF] = []
        start_angle = -math.pi / 2
        for i in range(count):
            angle = start_angle + (2 * math.pi * i) / count
            x = self._center.x() + self.ORBIT_RADIUS * math.cos(angle)
            y = self._center.y() + self.ORBIT_RADIUS * math.sin(angle)
            centers.append(QPointF(x, y))
        return centers

    def _position_near_cursor(self) -> None:
        cursor = QCursor.pos()
        screen = QGuiApplication.screenAt(cursor) or QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        x = cursor.x() - self.WINDOW_SIZE // 2
        y = cursor.y() - self.WINDOW_SIZE // 2
        x = max(geo.left() + 8, min(x, geo.right() - self.WINDOW_SIZE - 8))
        y = max(geo.top() + 8, min(y, geo.bottom() - self.WINDOW_SIZE - 8))
        self.move(x, y)

    def _start_open_animation(self) -> None:
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setStartValue(0.72)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._anim.valueChanged.connect(self._on_anim_tick)
        self._anim.start()

    def _on_anim_tick(self, value: float) -> None:
        self._anim_scale = float(value)
        self.update()

    def _close_btn_rect(self) -> QRectF:
        return QRectF(self._center.x() - 12, self._center.y() + 30, 24, 24)

    def _open_btn_rect(self) -> QRectF:
        return QRectF(self._center.x() - 52, self._center.y() + 18, 48, 22)

    def _folder_btn_rect(self) -> QRectF:
        return QRectF(self._center.x() + 4, self._center.y() + 18, 48, 22)

    def _hit_test_node(self, pos: QPointF) -> int:
        if self._state != "menu":
            return -1
        for i, nc in enumerate(self._node_centers):
            dx = pos.x() - nc.x()
            dy = pos.y() - nc.y()
            if math.hypot(dx, dy) <= self.NODE_RADIUS + 4:
                return i
        return -1

    def _hit_test_hub(self, pos: QPointF) -> bool:
        return math.hypot(pos.x() - self._center.x(), pos.y() - self._center.y()) <= self.HUB_RADIUS

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        pos = event.position()
        if self._drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            return

        new_idx = self._hit_test_node(pos)
        new_ctrl = ""
        if self._state == "done":
            if self._open_btn_rect().contains(pos):
                new_ctrl = "open"
            elif self._folder_btn_rect().contains(pos):
                new_ctrl = "folder"
            elif self._close_btn_rect().contains(pos):
                new_ctrl = "close"
        elif self._state in ("menu", "error"):
            if self._close_btn_rect().contains(pos):
                new_ctrl = "close"

        if new_idx != self._hovered_idx or new_ctrl != self._hovered_control:
            self._hovered_idx = new_idx
            self._hovered_control = new_ctrl
            if new_idx >= 0 or new_ctrl:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            elif self._hit_test_hub(pos):
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            if event.button() == Qt.MouseButton.RightButton:
                self.close()
            return

        pos = event.position()

        if self._state == "done":
            if self._open_btn_rect().contains(pos) and self._result_path:
                self._open_result_file()
                return
            if self._folder_btn_rect().contains(pos) and self._result_path:
                self._reveal_in_explorer()
                return
            if self._close_btn_rect().contains(pos):
                self.close()
                return

        if self._state in ("menu", "error") and self._close_btn_rect().contains(pos):
            self.close()
            return

        node_idx = self._hit_test_node(pos)
        if node_idx >= 0:
            self._trigger_action(self.actions[node_idx])
            return

        if self._hit_test_hub(pos):
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        # Click outside ring & hub dismisses the menu (unless currently working)
        if self._state != "working":
            dist = math.hypot(pos.x() - self._center.x(), pos.y() - self._center.y())
            if dist > self.ORBIT_RADIUS + self.NODE_RADIUS + 14:
                self.close()

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_offset is not None:
            self._drag_offset = None
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def _trigger_action(self, action: ActionItem) -> None:
        extra_files: list[Path] = []
        if action.needs_extra_files:
            selected, _ = QFileDialog.getOpenFileNames(
                self,
                action.extra_title,
                str(self.file_path.parent),
                action.extra_filter,
            )
            if not selected:
                return
            extra_files = [
                Path(p) for p in selected if Path(p).resolve() != self.file_path.resolve()
            ]
            if not extra_files:
                extra_files = [Path(p) for p in selected]

        self._state = "working"
        self._progress = 10
        self._status_text = f"{action.label}..."
        self._hovered_idx = -1
        self.setCursor(Qt.CursorShape.BusyCursor)
        self.update()

        self._worker = ConversionWorker(action, self.file_path, extra_files)
        self._worker.progress_changed.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_success)
        self._worker.finished_err.connect(self._on_error)
        self._worker.start()

    def _on_progress(self, pct: int, msg: str) -> None:
        self._progress = max(0, min(100, pct))
        self._status_text = msg
        self.update()

    def _on_success(self, out_path: str) -> None:
        self._state = "done"
        self._result_path = Path(out_path)
        self._progress = 100
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def _on_error(self, err_msg: str) -> None:
        self._state = "error"
        self._error_text = err_msg[:80]
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def _open_result_file(self) -> None:
        if self._result_path and self._result_path.exists():
            os.startfile(str(self._result_path))
            self.close()

    def _reveal_in_explorer(self) -> None:
        if not self._result_path:
            return
        target = str(self._result_path.resolve())
        if self._result_path.is_dir():
            os.startfile(target)
        else:
            subprocess.Popen(["explorer", "/select,", target])
        self.close()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        painter.translate(self._center)
        painter.scale(self._anim_scale, self._anim_scale)
        painter.translate(-self._center)

        if self._state == "menu" and self.actions:
            self._draw_orbit_ring(painter)
            self._draw_nodes(painter)

        self._draw_center_hub(painter)

    def _draw_orbit_ring(self, painter: QPainter) -> None:
        # Soft translucent ring track behind orbiting nodes
        ring_pen = QPen(QColor(15, 23, 42, 165), self.NODE_RADIUS * 2 + 12)
        painter.setPen(ring_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(self._center, self.ORBIT_RADIUS, self.ORBIT_RADIUS)

        # Subtle outer & inner hairline borders
        hair_pen = QPen(QColor(255, 255, 255, 32), 1.2)
        painter.setPen(hair_pen)
        painter.drawEllipse(
            self._center,
            self.ORBIT_RADIUS + self.NODE_RADIUS + 6,
            self.ORBIT_RADIUS + self.NODE_RADIUS + 6,
        )
        painter.drawEllipse(
            self._center,
            self.ORBIT_RADIUS - self.NODE_RADIUS - 6,
            self.ORBIT_RADIUS - self.NODE_RADIUS - 6,
        )

    def _draw_nodes(self, painter: QPainter) -> None:
        for idx, (action, nc) in enumerate(zip(self.actions, self._node_centers)):
            is_hovered = idx == self._hovered_idx
            r = self.NODE_RADIUS + (4 if is_hovered else 0)
            accent = QColor(action.color)

            # Outer glow on hover
            if is_hovered:
                glow = QRadialGradient(nc, r + 14)
                glow_c = QColor(accent)
                glow_c.setAlpha(110)
                glow.setColorAt(0.5, glow_c)
                glow.setColorAt(1.0, QColor(0, 0, 0, 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glow)
                painter.drawEllipse(nc, r + 14, r + 14)

            # Connector line from hub toward hovered node
            if is_hovered:
                conn_pen = QPen(QColor(accent.red(), accent.green(), accent.blue(), 140), 2.0)
                painter.setPen(conn_pen)
                painter.drawLine(self._center, nc)

            # Node circle fill
            bg_color = QColor(30, 41, 59, 245) if not is_hovered else QColor(38, 52, 74, 255)
            border_color = accent if is_hovered else QColor(accent.red(), accent.green(), accent.blue(), 170)
            painter.setPen(QPen(border_color, 2.4 if is_hovered else 1.8))
            painter.setBrush(bg_color)
            painter.drawEllipse(nc, r, r)

            # Colored badge text
            badge_font = QFont("Segoe UI", 10, QFont.Weight.Bold)
            painter.setFont(badge_font)
            painter.setPen(accent.lighter(125))
            badge_rect = QRectF(nc.x() - r, nc.y() - 20, r * 2, 20)
            painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, action.badge)

            # Action label
            label_font = QFont("Segoe UI", 8, QFont.Weight.DemiBold)
            painter.setFont(label_font)
            painter.setPen(QColor(241, 245, 249))
            label_rect = QRectF(nc.x() - r + 2, nc.y() + 1, r * 2 - 4, 22)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, action.label)

    def _draw_center_hub(self, painter: QPainter) -> None:
        r = self.HUB_RADIUS

        # Drop shadow glow
        shadow = QRadialGradient(self._center, r + 20)
        shadow.setColorAt(0.6, QColor(0, 0, 0, 150))
        shadow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shadow)
        painter.drawEllipse(self._center, r + 20, r + 20)

        # Hub background
        hub_color = QColor(15, 23, 42, 245)
        border_color = QColor(255, 255, 255, 45)
        if self._state == "done":
            border_color = QColor("#10B981")
        elif self._state == "error":
            border_color = QColor("#EF4444")
        elif self._hovered_idx >= 0:
            border_color = QColor(self.actions[self._hovered_idx].color)

        painter.setPen(QPen(border_color, 2.2))
        painter.setBrush(hub_color)
        painter.drawEllipse(self._center, r, r)

        if self._state == "working":
            self._draw_working_hub(painter, r)
        elif self._state == "done":
            self._draw_done_hub(painter)
        elif self._state == "error":
            self._draw_error_hub(painter)
        else:
            self._draw_menu_hub(painter)

    def _draw_menu_hub(self, painter: QPainter) -> None:
        # Category pill
        pill_rect = QRectF(self._center.x() - 28, self._center.y() - 38, 56, 20)
        pill_path = QPainterPath()
        pill_path.addRoundedRect(pill_rect, 10, 10)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(59, 130, 246, 55))
        painter.drawPath(pill_path)

        painter.setFont(QFont("Segoe UI", 8, QFont.Weight.Bold))
        painter.setPen(QColor("#60A5FA"))
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, self.category)

        # Filename (elided)
        name_font = QFont("Segoe UI", 8, QFont.Weight.DemiBold)
        painter.setFont(name_font)
        painter.setPen(QColor(241, 245, 249))
        fm = QFontMetrics(name_font)
        elided = fm.elidedText(self.file_path.name, Qt.TextElideMode.ElideMiddle, 104)
        painter.drawText(
            QRectF(self._center.x() - 54, self._center.y() - 12, 108, 20),
            Qt.AlignmentFlag.AlignCenter,
            elided,
        )

        # Subtitle or hovered action name
        painter.setFont(QFont("Segoe UI", 7))
        if not self.actions:
            painter.setPen(QColor("#F87171"))
            sub = "No conversions"
        elif self._hovered_idx >= 0:
            painter.setPen(QColor(self.actions[self._hovered_idx].color).lighter(130))
            sub = self.actions[self._hovered_idx].label
        else:
            painter.setPen(QColor(148, 163, 184))
            sub = "OrbWheel"
        painter.drawText(
            QRectF(self._center.x() - 52, self._center.y() + 8, 104, 16),
            Qt.AlignmentFlag.AlignCenter,
            sub,
        )

        # Close button (×)
        self._draw_close_button(painter)

    def _draw_working_hub(self, painter: QPainter, r: float) -> None:
        # Progress arc
        arc_rect = QRectF(self._center.x() - r + 5, self._center.y() - r + 5, (r - 5) * 2, (r - 5) * 2)
        pen = QPen(QColor("#38BDF8"), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        span = int(-self._progress * 3.6 * 16)
        painter.drawArc(arc_rect, 90 * 16, span)

        painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        painter.setPen(QColor(248, 250, 252))
        painter.drawText(
            QRectF(self._center.x() - 45, self._center.y() - 22, 90, 24),
            Qt.AlignmentFlag.AlignCenter,
            f"{self._progress}%",
        )

        msg_font = QFont("Segoe UI", 7)
        painter.setFont(msg_font)
        painter.setPen(QColor(148, 163, 184))
        elided = QFontMetrics(msg_font).elidedText(self._status_text, Qt.TextElideMode.ElideRight, 98)
        painter.drawText(
            QRectF(self._center.x() - 50, self._center.y() + 6, 100, 18),
            Qt.AlignmentFlag.AlignCenter,
            elided,
        )

    def _draw_done_hub(self, painter: QPainter) -> None:
        painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        painter.setPen(QColor("#34D399"))
        painter.drawText(
            QRectF(self._center.x() - 50, self._center.y() - 36, 100, 22),
            Qt.AlignmentFlag.AlignCenter,
            "Saved!",
        )

        name_font = QFont("Segoe UI", 8)
        painter.setFont(name_font)
        painter.setPen(QColor(226, 232, 240))
        out_name = self._result_path.name if self._result_path else ""
        elided = QFontMetrics(name_font).elidedText(out_name, Qt.TextElideMode.ElideMiddle, 104)
        painter.drawText(
            QRectF(self._center.x() - 52, self._center.y() - 12, 104, 20),
            Qt.AlignmentFlag.AlignCenter,
            elided,
        )

        self._draw_pill_btn(painter, self._open_btn_rect(), "Open", self._hovered_control == "open")
        self._draw_pill_btn(painter, self._folder_btn_rect(), "Folder", self._hovered_control == "folder")

    def _draw_error_hub(self, painter: QPainter) -> None:
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        painter.setPen(QColor("#F87171"))
        painter.drawText(
            QRectF(self._center.x() - 50, self._center.y() - 34, 100, 20),
            Qt.AlignmentFlag.AlignCenter,
            "Failed",
        )
        err_font = QFont("Segoe UI", 7)
        painter.setFont(err_font)
        painter.setPen(QColor(226, 232, 240))
        painter.drawText(
            QRectF(self._center.x() - 52, self._center.y() - 12, 104, 36),
            Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
            self._error_text,
        )
        self._draw_close_button(painter)

    def _draw_close_button(self, painter: QPainter) -> None:
        rect = self._close_btn_rect()
        hovered = self._hovered_control == "close"
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(239, 68, 68, 180) if hovered else QColor(51, 65, 85, 180))
        painter.drawEllipse(rect)
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.setPen(QColor(248, 250, 252))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "×")

    def _draw_pill_btn(self, painter: QPainter, rect: QRectF, text: str, hovered: bool) -> None:
        path = QPainterPath()
        path.addRoundedRect(rect, 9, 9)
        painter.setPen(QPen(QColor(52, 211, 153, 180) if hovered else QColor(148, 163, 184, 90), 1.2))
        painter.setBrush(QColor(16, 185, 129, 75) if hovered else QColor(30, 41, 59, 220))
        painter.drawPath(path)
        painter.setFont(QFont("Segoe UI", 7, QFont.Weight.DemiBold))
        painter.setPen(QColor(248, 250, 252))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
