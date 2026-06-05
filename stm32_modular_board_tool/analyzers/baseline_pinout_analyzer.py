from __future__ import annotations

import sqlite3
from collections import Counter

from stm32_modular_board_tool.models.constants import PACKAGE_PIN_COUNTS, package_raw_pin_name


def generate_baseline_pinout(conn: sqlite3.Connection, selected_packages: tuple[str, ...]) -> int:
    inserted = 0
    for package_name in selected_packages:
        pin_count = PACKAGE_PIN_COUNTS[package_name]
        total_mcus = conn.execute(
            """
            SELECT COUNT(*)
            FROM mcu m
            JOIN mcu_status s ON s.mcu_id = m.id
            WHERE m.package_name = ?
              AND s.included_in_grouping = 1
            """,
            (package_name,),
        ).fetchone()[0]
        if total_mcus == 0:
            continue

        for physical_pin_number in range(1, pin_count + 1):
            rows = conn.execute(
                """
                SELECT p.canonical_pin_name, p.electrical_class
                FROM mcu_package_pin p
                JOIN mcu m ON m.id = p.mcu_id
                JOIN mcu_status s ON s.mcu_id = m.id
                WHERE m.package_name = ?
                  AND p.physical_pin_number = ?
                  AND s.included_in_grouping = 1
                """,
                (package_name, physical_pin_number),
            ).fetchall()
            if not rows:
                continue
            name_counts = Counter(row["canonical_pin_name"] or "UNKNOWN" for row in rows)
            class_counts = Counter(row["electrical_class"] or "io" for row in rows)
            baseline_name, support_count = name_counts.most_common(1)[0]
            baseline_class = class_counts.most_common(1)[0][0]
            support_percent = round((support_count / total_mcus) * 100.0, 2)
            conflict_count = max(0, len(name_counts) - 1)
            priority_class = _priority_class(baseline_class, support_percent)
            conn.execute(
                """
                INSERT INTO baseline_pin (
                    package_name, group_id, physical_pin_number, baseline_pin_name,
                    baseline_electrical_class, baseline_function_summary,
                    support_count, total_count, support_percent, conflict_count,
                    priority_class, plain_english_summary, kicad_action_hint,
                    risk_note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    package_name,
                    None,
                    physical_pin_number,
                    baseline_name,
                    baseline_class,
                    _function_summary(conn, package_name, physical_pin_number),
                    support_count,
                    total_mcus,
                    support_percent,
                    conflict_count,
                    priority_class,
                    _plain_summary(physical_pin_number, baseline_name, support_percent, priority_class),
                    (
                        f"Route {package_raw_pin_name(package_name, physical_pin_number)} "
                        f"to CARD_LANE_{physical_pin_number:03d}."
                    ),
                    _risk_note(baseline_class, conflict_count),
                ),
            )
            inserted += 1
    conn.commit()
    return inserted


def _priority_class(electrical_class: str, support_percent: float) -> str:
    if electrical_class == "power":
        return "dedicated power cell"
    if electrical_class == "ground":
        return "dedicated ground cell"
    if electrical_class == "debug":
        return "service attach required"
    if electrical_class == "reset":
        return "reset service required"
    if electrical_class == "boot":
        return "boot service required"
    if electrical_class == "oscillator":
        return "local oscillator option"
    if support_percent >= 100.0:
        return "fixed"
    if support_percent >= 90.0:
        return "high-confidence baseline"
    if support_percent >= 75.0:
        return "high-care"
    if support_percent >= 50.0:
        return "matrix/card-variant needed"
    return "do not standardize blindly"


def _function_summary(conn: sqlite3.Connection, package_name: str, physical_pin_number: int) -> str:
    rows = conn.execute(
        """
        SELECT pf.function_name, COUNT(*) AS count
        FROM pin_function pf
        JOIN mcu_package_pin p ON p.id = pf.mcu_package_pin_id
        JOIN mcu m ON m.id = p.mcu_id
        WHERE m.package_name = ?
          AND p.physical_pin_number = ?
        GROUP BY pf.function_name
        ORDER BY count DESC, pf.function_name
        LIMIT 5
        """,
        (package_name, physical_pin_number),
    ).fetchall()
    if not rows:
        return "No alternate functions imported."
    return ", ".join(row["function_name"] for row in rows)


def _plain_summary(pin_number: int, baseline_name: str, support_percent: float, priority_class: str) -> str:
    return (
        f"Pin {pin_number} is usually {baseline_name}. "
        f"The baseline support is {support_percent:.2f}% and the priority is {priority_class}."
    )


def _risk_note(electrical_class: str, conflict_count: int) -> str:
    if conflict_count:
        return "This pin has imported conflicts and needs engineer review before layout lock."
    if electrical_class in {"power", "ground", "debug", "reset", "boot"}:
        return "Special pins must be checked against the selected profile before target power is enabled."
    return "Wrong raw lane routing breaks package-to-parent mapping."
