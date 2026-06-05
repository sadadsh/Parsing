from __future__ import annotations

import math
import sqlite3
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QBrush, QPen
from PyQt6.QtWidgets import QGraphicsRectItem, QGraphicsScene, QGraphicsTextItem, QGraphicsView

from stm32_modular_board_tool.database.connection import connect
from stm32_modular_board_tool.models.constants import PACKAGE_PIN_COUNTS, lane_name


class LqfpPackageGraphicsView(QGraphicsView):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(420, 420)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(self.renderHints())
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def load_package(self, database_path: Path, package_name: str) -> None:
        scene = QGraphicsScene(self)
        self.setScene(scene)
        if not database_path.exists():
            self._draw_empty(scene, "No database yet")
            return
        try:
            rows = _baseline_rows(database_path, package_name)
        except sqlite3.Error as exc:
            self._draw_empty(scene, f"Database error: {exc}")
            return
        if not rows:
            self._draw_empty(scene, f"No baseline data for {package_name}")
            return
        self._draw_package(scene, package_name, rows)

    def _draw_empty(self, scene: QGraphicsScene, message: str) -> None:
        text = scene.addText(message)
        text.setDefaultTextColor(QColor("#4b5563"))
        text.setPos(10, 10)
        scene.setSceneRect(QRectF(0, 0, 420, 420))

    def _draw_package(self, scene: QGraphicsScene, package_name: str, rows: dict[int, sqlite3.Row]) -> None:
        pin_count = PACKAGE_PIN_COUNTS.get(package_name, len(rows))
        body_rect = QRectF(110, 110, 220, 220)
        body = scene.addRect(body_rect, QPen(QColor("#2f3946"), 2), QBrush(QColor("#e7ebef")))
        body.setToolTip(package_name)
        title = scene.addText(package_name)
        title.setDefaultTextColor(QColor("#202428"))
        title.setPos(178, 200)

        pins_per_side = math.ceil(pin_count / 4)
        pin_w = 12
        pin_h = 18
        gap = 220 / pins_per_side

        for pin in range(1, pin_count + 1):
            side = (pin - 1) // pins_per_side
            offset = (pin - 1) % pins_per_side
            baseline = rows.get(pin)
            color = _priority_color(baseline["priority_class"] if baseline else "")
            if side == 0:
                x = 110 + offset * gap + 2
                y = 82
            elif side == 1:
                x = 334
                y = 110 + offset * gap + 2
            elif side == 2:
                x = 110 + (pins_per_side - offset - 1) * gap + 2
                y = 334
            else:
                x = 82
                y = 110 + (pins_per_side - offset - 1) * gap + 2

            item = QGraphicsRectItem(QRectF(x, y, pin_w, pin_h))
            item.setBrush(QBrush(color))
            item.setPen(QPen(QColor("#3d4652"), 1))
            if baseline:
                item.setToolTip(
                    "\n".join(
                        [
                            f"Pin {pin}",
                            f"Lane: {lane_name(pin)}",
                            f"Baseline: {baseline['baseline_pin_name']}",
                            f"Support: {baseline['support_percent']}%",
                            f"Priority: {baseline['priority_class']}",
                        ]
                    )
                )
            scene.addItem(item)
            if pin % 8 == 1:
                label = QGraphicsTextItem(str(pin))
                label.setDefaultTextColor(QColor("#36404c"))
                label.setScale(0.72)
                label.setPos(x - 2, y - 14 if side in {0, 2} else y - 2)
                scene.addItem(label)

        legend_items = [
            ("fixed", "#7dbd89"),
            ("service/special", "#f1c45b"),
            ("high-care", "#e88955"),
            ("review", "#d45b5b"),
        ]
        lx, ly = 18, 370
        for label, color in legend_items:
            scene.addRect(QRectF(lx, ly, 12, 12), QPen(QColor("#3d4652"), 1), QBrush(QColor(color)))
            text = scene.addText(label)
            text.setDefaultTextColor(QColor("#202428"))
            text.setScale(0.75)
            text.setPos(lx + 18, ly - 5)
            lx += 100
        scene.setSceneRect(QRectF(0, 0, 440, 430))


def _baseline_rows(database_path: Path, package_name: str) -> dict[int, sqlite3.Row]:
    with connect(database_path) as conn:
        return {
            int(row["physical_pin_number"]): row
            for row in conn.execute(
                """
                SELECT physical_pin_number, baseline_pin_name, support_percent,
                       priority_class
                FROM baseline_pin
                WHERE package_name = ?
                ORDER BY physical_pin_number
                """,
                (package_name,),
            )
        }


def _priority_color(priority_class: str) -> QColor:
    text = (priority_class or "").lower()
    if text == "fixed" or "high-confidence" in text:
        return QColor("#7dbd89")
    if "service" in text or "power" in text or "ground" in text or "reset" in text or "boot" in text or "oscillator" in text:
        return QColor("#f1c45b")
    if "high-care" in text or "matrix" in text:
        return QColor("#e88955")
    if "do not" in text:
        return QColor("#d45b5b")
    return QColor("#c8d0d9")
