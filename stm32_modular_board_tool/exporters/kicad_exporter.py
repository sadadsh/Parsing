from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from stm32_modular_board_tool.models.constants import (
    GLOBAL_NETS,
    HYPERBUS_NETS,
    LANE_COUNT,
    PACKAGE_PIN_COUNTS,
    SERVICE_NETS,
    lane_bank,
    lane_name,
    package_raw_pin_name,
)


def export_kicad_files(conn: sqlite3.Connection, export_root: Path, selected_packages: tuple[str, ...]) -> int:
    out = export_root / "kicad_exports"
    out.mkdir(parents=True, exist_ok=True)
    count = 0

    for package_name in selected_packages:
        pin_count = PACKAGE_PIN_COUNTS[package_name]
        path = out / f"{package_name.lower()}_card_pin_to_connector_map.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["package", "physical_pin_number", "package_raw_net", "parent_lane", "lane_bank", "baseline_pin_name", "priority_class"])
            baseline_rows = {
                int(row["physical_pin_number"]): row
                for row in conn.execute(
                    "SELECT * FROM baseline_pin WHERE package_name = ?",
                    (package_name,),
                )
            }
            for pin in range(1, pin_count + 1):
                baseline = baseline_rows.get(pin)
                writer.writerow(
                    [
                        package_name,
                        pin,
                        package_raw_pin_name(package_name, pin),
                        lane_name(pin),
                        lane_bank(pin),
                        baseline["baseline_pin_name"] if baseline else "",
                        baseline["priority_class"] if baseline else "",
                    ]
                )
        count += 1

    with (out / "parent_board_card_connector_pinout.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["connector_lane", "lane_number", "bank", "rev_a_use", "future_use", "notes"])
        for index in range(1, LANE_COUNT + 1):
            rev_a_use = "LQFP64/LQFP100" if index <= 100 else "reserved"
            future = "LQFP144/LQFP176" if index > 100 else "all packages using this pin number"
            writer.writerow([lane_name(index), index, lane_bank(index), rev_a_use, future, "Package-neutral raw lane."])
    count += 1

    with (out / "parent_board_global_net_names.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["category", "net_name"])
        for net in GLOBAL_NETS:
            writer.writerow(["global_rail", net])
        for net in SERVICE_NETS:
            writer.writerow(["service", net])
        for net in HYPERBUS_NETS:
            writer.writerow(["hyperbus", net])
        for index in range(1, LANE_COUNT + 1):
            writer.writerow(["card_lane", lane_name(index)])
    count += 1

    _write_reusable_cell_instance_list(conn, out / "reusable_cell_instance_list.csv")
    count += 1
    (out / "parent_board_reusable_cells_checklist.md").write_text(_reusable_cell_checklist(conn), encoding="utf-8")
    count += 1
    (out / "full_kicad_build_checklist.md").write_text(_full_kicad_checklist(conn), encoding="utf-8")
    count += 1
    (out / "raw_lane_testpad_checklist.md").write_text(_raw_lane_testpad_checklist(), encoding="utf-8")
    count += 1
    return count


def _write_reusable_cell_instance_list(conn: sqlite3.Connection, path: Path) -> None:
    rows = conn.execute(
        """
        SELECT i.instance_name, t.cell_name, t.cell_category, i.board_location,
               i.kicad_sheet_name, i.connected_lane, i.connected_pin_package,
               i.connected_physical_pin, i.implementation_status,
               i.verification_status, i.notes
        FROM hardware_cell_instance i
        JOIN hardware_cell_template t ON t.id = i.template_id
        ORDER BY t.cell_category, i.instance_name
        """
    ).fetchall()
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(rows[0].keys() if rows else ["instance_name", "cell_name"])
        for row in rows:
            writer.writerow([row[key] for key in row.keys()])


def _reusable_cell_checklist(conn: sqlite3.Connection) -> str:
    rows = conn.execute(
        """
        SELECT i.instance_name, t.cell_name, i.connected_lane, i.board_location, i.notes
        FROM hardware_cell_instance i
        JOIN hardware_cell_template t ON t.id = i.template_id
        ORDER BY i.instance_name
        """
    ).fetchall()
    lines = ["# Parent Board Reusable Cells Checklist", ""]
    for row in rows:
        lane = f" on {row['connected_lane']}" if row["connected_lane"] else ""
        lines.append(f"- [ ] {row['instance_name']} - {row['cell_name']}{lane} - {row['board_location']}")
    lines.append("")
    return "\n".join(lines)


def _full_kicad_checklist(conn: sqlite3.Connection) -> str:
    lines = [
        "# Full KiCad Build Checklist",
        "",
        "## Global Safety",
        "",
        "- [ ] VTARGET load switch defaults off.",
        "- [ ] Service drivers default high-Z.",
        "- [ ] CARD_PRESENT_N and CARD_ID straps are readable without target power.",
        "- [ ] MCP Gen-2 HyperBus memory is owned by parent STM32H7.",
        "- [ ] No card-side profile storage is present.",
        "",
        "## Lane Requirements",
        "",
    ]
    rows = conn.execute(
        """
        SELECT package_name, physical_pin_number, lane_name, requirement_name,
               requirement_class, verification_hint
        FROM pin_lane_requirement
        ORDER BY package_name, physical_pin_number, priority
        LIMIT 1000
        """
    ).fetchall()
    for row in rows:
        lines.append(
            f"- [ ] {row['package_name']} pin {row['physical_pin_number']:03d} "
            f"{row['lane_name']} - {row['requirement_name']} - {row['verification_hint']}"
        )
    lines.append("")
    return "\n".join(lines)


def _raw_lane_testpad_checklist() -> str:
    lines = ["# Raw Lane Test Pad Checklist", ""]
    for index in range(1, LANE_COUNT + 1):
        lines.append(f"- [ ] TP_LANE_{index:03d} connected to {lane_name(index)}")
    lines.append("")
    return "\n".join(lines)
