from __future__ import annotations

import csv
import sqlite3
from pathlib import Path


def export_reports(conn: sqlite3.Connection, export_root: Path, selected_packages: tuple[str, ...]) -> int:
    database_dir = export_root / "database_reports"
    pinout_dir = export_root / "pinout_reports"
    guides_dir = export_root / "human_readable_guides"
    for folder in (database_dir, pinout_dir, guides_dir):
        folder.mkdir(parents=True, exist_ok=True)

    count = 0
    for package_name in selected_packages:
        (database_dir / f"{package_name.lower()}_database_health_report.md").write_text(
            _database_health_report(conn, package_name),
            encoding="utf-8",
        )
        count += 1
        _write_csv(
            pinout_dir / f"{package_name.lower()}_baseline_pinout_report.csv",
            conn.execute(
                """
                SELECT physical_pin_number, baseline_pin_name, baseline_electrical_class,
                       support_count, total_count, support_percent, conflict_count,
                       priority_class, kicad_action_hint, risk_note
                FROM baseline_pin
                WHERE package_name = ?
                ORDER BY physical_pin_number
                """,
                (package_name,),
            ).fetchall(),
        )
        count += 1
        _write_csv(
            pinout_dir / f"{package_name.lower()}_high_care_pins.csv",
            conn.execute(
                """
                SELECT physical_pin_number, baseline_pin_name, support_percent,
                       conflict_count, priority_class, risk_note
                FROM baseline_pin
                WHERE package_name = ?
                  AND (
                      conflict_count > 0
                      OR priority_class IN (
                          'high-care',
                          'matrix/card-variant needed',
                          'do not standardize blindly',
                          'service attach required',
                          'dedicated power cell',
                          'dedicated ground cell'
                      )
                  )
                ORDER BY physical_pin_number
                """,
                (package_name,),
            ).fetchall(),
        )
        count += 1

    _write_csv(
        pinout_dir / "exact_pinout_groups.csv",
        conn.execute(
            """
            SELECT package_name, group_level, group_name, hash, mcu_count,
                   compatibility_score, plain_english_summary
            FROM pinout_group
            ORDER BY package_name, group_name
            """
        ).fetchall(),
    )
    count += 1

    (database_dir / "missing_data_report.md").write_text(_missing_data_report(conn), encoding="utf-8")
    (database_dir / "manual_changes_pending_review.md").write_text(_manual_changes_report(conn), encoding="utf-8")
    (guides_dir / "what_each_hardware_cell_does.md").write_text(_hardware_cell_guide(conn), encoding="utf-8")
    (guides_dir / "how_to_route_each_pin_type.md").write_text(_route_pin_type_guide(), encoding="utf-8")
    (guides_dir / "engineer_review_packet.md").write_text(_engineer_review_packet(conn), encoding="utf-8")
    (guides_dir / "first_revision_build_order.md").write_text(_first_revision_build_order(), encoding="utf-8")
    count += 6
    return count


def _database_health_report(conn: sqlite3.Connection, package_name: str) -> str:
    mcu_count = conn.execute("SELECT COUNT(*) FROM mcu WHERE package_name = ?", (package_name,)).fetchone()[0]
    pin_count = conn.execute(
        "SELECT COUNT(*) FROM mcu_package_pin WHERE package_name = ?",
        (package_name,),
    ).fetchone()[0]
    low_completeness = conn.execute(
        """
        SELECT COUNT(*)
        FROM mcu_status s
        JOIN mcu m ON m.id = s.mcu_id
        WHERE m.package_name = ?
          AND s.validation_status != 'valid'
        """,
        (package_name,),
    ).fetchone()[0]
    return "\n".join(
        [
            f"# {package_name} Database Health",
            "",
            f"- Imported MCUs: {mcu_count}",
            f"- Imported package pins: {pin_count}",
            f"- MCUs needing review: {low_completeness}",
            "",
            "## Export Gate",
            "",
            "Before firmware export, review any missing voltage, reset, BOOT0, and SWD data.",
            "Target rails must remain off unless card ID and profile validation pass.",
            "",
        ]
    )


def _missing_data_report(conn: sqlite3.Connection) -> str:
    rows = conn.execute(
        """
        SELECT m.part_number, m.package_name, s.completeness_score, s.validation_status,
               b.swdio_pin_name, b.swclk_pin_name, b.nrst_pin_name, b.boot0_pin_name
        FROM mcu m
        JOIN mcu_status s ON s.mcu_id = m.id
        LEFT JOIN mcu_boot_debug_rule b ON b.mcu_id = m.id
        WHERE s.validation_status != 'valid'
           OR b.swdio_pin_name IS NULL
           OR b.swclk_pin_name IS NULL
           OR b.nrst_pin_name IS NULL
        ORDER BY m.package_name, m.part_number
        LIMIT 500
        """
    ).fetchall()
    lines = ["# Missing Data Report", ""]
    if not rows:
        lines.append("No major missing-data items found by the current validator.")
    else:
        lines.extend(["| Part | Package | Score | Status | SWDIO | SWCLK | NRST | BOOT0 |", "|---|---:|---:|---|---|---|---|---|"])
        for row in rows:
            lines.append(
                f"| {row['part_number']} | {row['package_name']} | {row['completeness_score']} | "
                f"{row['validation_status']} | {row['swdio_pin_name'] or ''} | {row['swclk_pin_name'] or ''} | "
                f"{row['nrst_pin_name'] or ''} | {row['boot0_pin_name'] or ''} |"
            )
    lines.append("")
    return "\n".join(lines)


def _manual_changes_report(conn: sqlite3.Connection) -> str:
    rows = conn.execute(
        """
        SELECT change_type, target_table, target_id, field_name, old_value, new_value,
               reason, status, created_at
        FROM manual_change_log
        WHERE status NOT IN ('approved', 'approved_with_warning', 'rejected')
        ORDER BY created_at DESC
        """
    ).fetchall()
    lines = ["# Manual Changes Pending Review", ""]
    if not rows:
        lines.append("No pending manual changes.")
    else:
        for row in rows:
            lines.append(f"- {row['created_at']}: {row['change_type']} {row['target_table']}.{row['field_name']} -> {row['new_value']} ({row['status']})")
    lines.append("")
    return "\n".join(lines)


def _hardware_cell_guide(conn: sqlite3.Connection) -> str:
    rows = conn.execute(
        """
        SELECT cell_name, cell_category, plain_english_name, short_purpose,
               technical_purpose, location_preference, reuse_level,
               kicad_sheet_template, verification_method
        FROM hardware_cell_template
        ORDER BY cell_category, cell_name
        """
    ).fetchall()
    lines = ["# What Each Hardware Cell Does", ""]
    for row in rows:
        lines.extend(
            [
                f"## {row['cell_name']}",
                "",
                f"- Plain name: {row['plain_english_name']}",
                f"- Category: {row['cell_category']}",
                f"- Purpose: {row['short_purpose']}",
                f"- Technical: {row['technical_purpose']}",
                f"- Lives on: {row['location_preference']}",
                f"- Reuse level: {row['reuse_level']}",
                f"- KiCad template: {row['kicad_sheet_template']}",
                f"- Verification: {row['verification_method']}",
                "",
            ]
        )
    return "\n".join(lines)


def _route_pin_type_guide() -> str:
    return "\n".join(
        [
            "# How To Route Each Pin Type",
            "",
            "## Raw IO",
            "",
            "Route package raw pin to the matching CARD_LANE_xxx net, then expose it at the parent raw header and test pad.",
            "",
            "## Power",
            "",
            "Keep local socket-card decoupling close to the package pins. The parent target rail must pass through programmable regulation, current monitoring, load switch, fault latch, and discharge support.",
            "",
            "## Ground",
            "",
            "Use low-impedance return paths and continuity checks from socket card to parent board ground.",
            "",
            "## Debug",
            "",
            "Keep SWD service drivers high-Z until card ID, package profile, rail limit, and fault monitor validation pass.",
            "",
            "## Reset And BOOT0",
            "",
            "Use level-safe or open-drain behavior. Passive defaults should be valid without firmware drive.",
            "",
        ]
    )


def _engineer_review_packet(conn: sqlite3.Connection) -> str:
    mcu_count = conn.execute("SELECT COUNT(*) FROM mcu").fetchone()[0]
    baseline_count = conn.execute("SELECT COUNT(*) FROM baseline_pin").fetchone()[0]
    lane_count = conn.execute("SELECT COUNT(*) FROM pin_lane_requirement").fetchone()[0]
    cell_count = conn.execute("SELECT COUNT(*) FROM hardware_cell_template").fetchone()[0]
    return "\n".join(
        [
            "# Engineer Review Packet",
            "",
            f"- Imported MCUs: {mcu_count}",
            f"- Baseline pins: {baseline_count}",
            f"- Lane requirements: {lane_count}",
            f"- Hardware cell templates: {cell_count}",
            "",
            "## Non-Negotiable Safety Rules",
            "",
            "1. No target rail turns on before card ID and profile validation.",
            "2. Plug-in cards do not store the STM32 database.",
            "3. Parent STM32H7 owns the MCP Gen-2 HyperBus memory device.",
            "4. SQLite stays on the Windows engineering app.",
            "5. Parent firmware uses compact binary profile packages.",
            "",
        ]
    )


def _first_revision_build_order() -> str:
    passes = [
        "Pass 0 - Architecture lock and connector contract",
        "Pass 1 - Input power",
        "Pass 2 - Parent rails",
        "Pass 3 - Parent STM32H7 control",
        "Pass 3.5 - HyperBus MCP bring-up",
        "Pass 4 - Fault guard and rail sense",
        "Pass 5 - Card connector and passive card ID",
        "Pass 6 - Target rail rack",
        "Pass 7 - LQFP64 plug-in card",
        "Pass 8 - Service banks",
        "Pass 9 - Raw header and probe bank",
        "Pass 10 - LQFP100 plug-in card",
        "Pass 11 - Screen and front panel",
    ]
    lines = ["# First Revision Build Order", ""]
    lines.extend(f"- {item}" for item in passes)
    lines.append("")
    return "\n".join(lines)


def _write_csv(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = list(rows)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(rows[0].keys())
        for row in rows:
            writer.writerow([row[key] for key in row.keys()])
