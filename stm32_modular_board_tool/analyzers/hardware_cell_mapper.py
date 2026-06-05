from __future__ import annotations

import sqlite3

from stm32_modular_board_tool.models.constants import LANE_COUNT, lane_name


def generate_hardware_cell_instances(conn: sqlite3.Connection) -> int:
    cell_ids = _cell_id_map(conn)
    inserted = 0
    for lane_index in range(1, LANE_COUNT + 1):
        lane = lane_name(lane_index)
        inserted += _insert_instance(
            conn,
            cell_ids,
            "RAW_LANE_TESTPAD_CELL",
            f"TP_LANE_{lane_index:03d}",
            "parent_board/raw_lane_banks",
            "08_raw_lane_banks",
            "TP",
            lane,
            None,
            lane_index,
            "One test pad per universal raw lane.",
        )
        inserted += _insert_instance(
            conn,
            cell_ids,
            "RAW_LANE_HEADER_CELL",
            f"J_LANE_{lane_index:03d}",
            "parent_board/raw_lane_banks",
            "08_raw_lane_banks",
            "J",
            lane,
            None,
            lane_index,
            "One raw header access point per universal lane.",
        )

    for cell_name, instance_name, location, sheet, notes in (
        ("CARD_CONNECTOR_MAIN_CELL", "J_CARD_MAIN", "parent_board/card_connector", "05_card_connector", "Main parent-card connector."),
        ("CARD_PRESENT_STRAP_CELL", "CARD_PRESENT_STRAPS", "plug_in_cards/card_straps", "04_card_straps", "Passive present detect."),
        ("PASSIVE_CARD_ID_STRAP_CELL", "CARD_ID_STRAPS", "plug_in_cards/card_straps", "04_card_straps", "Passive card identity, no memory device."),
        ("CARD_REVISION_STRAP_CELL", "CARD_REV_STRAPS", "plug_in_cards/card_straps", "04_card_straps", "Passive card revision."),
        ("VTARGET_LOAD_SWITCH_CELL", "U_VTARGET_LOAD_SWITCH", "parent_board/target_rail_rack", "06_target_rail_rack", "Final safety gate for VTARGET."),
        ("PROGRAMMABLE_VTARGET_REGULATOR_CELL", "U_VTARGET_PROGRAMMER", "parent_board/target_rail_rack", "06_target_rail_rack", "Programmable safe-probe target rail."),
        ("VTARGET_CURRENT_MONITOR_CELL", "U_VTARGET_CURRENT_MON", "parent_board/target_rail_rack", "06_target_rail_rack", "Current monitor for safe probe and fault logging."),
        ("VTARGET_DISCHARGE_CELL", "Q_VTARGET_DISCHARGE", "parent_board/target_rail_rack", "06_target_rail_rack", "Target rail discharge after shutdown."),
        ("TARGET_SWD_ATTACH_CELL", "U_TARGET_SWD_ATTACH", "parent_board/service_banks", "07_service_banks", "Voltage-aware target SWD attach path."),
        ("NRST_SENSE_DRIVE_CELL", "U_TARGET_NRST", "parent_board/service_banks", "07_service_banks", "Safe target reset control."),
        ("BOOT0_DRIVE_CELL", "U_TARGET_BOOT0", "parent_board/service_banks", "07_service_banks", "Safe target BOOT0 control."),
        ("TARGET_BOOT_UART_ATTACH_CELL", "U_TARGET_BOOT_UART", "parent_board/service_banks", "07_service_banks", "Boot UART service attach."),
        ("HYPERBUS_MCP_MEMORY_CELL", "U_HYPERBUS_MCP", "parent_board/hyperbus_mcp_memory", "04_hyperbus_mcp_memory", "S76HL512TC0BHB000 profile storage and runtime memory."),
        ("SCREEN_CONNECTOR_CELL", "J_SCREEN", "parent_board/screen_front_panel", "09_screen_front_panel", "Front panel screen connector."),
        ("LQFP64_SOCKET_CELL", "U_LQFP64_SOCKET", "plug_in_cards/lqfp64_card", "01_socket_lqfp64", "LQFP64 socket card target socket."),
        ("LQFP100_SOCKET_CELL", "U_LQFP100_SOCKET", "plug_in_cards/lqfp100_card", "01_socket_lqfp100", "LQFP100 socket card target socket."),
    ):
        inserted += _insert_instance(
            conn,
            cell_ids,
            cell_name,
            instance_name,
            location,
            sheet,
            None,
            None,
            None,
            None,
            notes,
        )
    conn.commit()
    return inserted


def _insert_instance(
    conn: sqlite3.Connection,
    cell_ids: dict[str, int],
    cell_name: str,
    instance_name: str,
    board_location: str,
    sheet_name: str,
    refdes_prefix: str | None,
    lane: str | None,
    package: str | None,
    physical_pin: int | None,
    notes: str,
) -> int:
    template_id = cell_ids.get(cell_name)
    if template_id is None:
        return 0
    conn.execute(
        """
        INSERT INTO hardware_cell_instance (
            template_id, instance_name, board_location, kicad_sheet_name,
            kicad_refdes_prefix, connected_lane, connected_pin_package,
            connected_physical_pin, implementation_status, verification_status,
            notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(instance_name) DO UPDATE SET
            template_id = excluded.template_id,
            board_location = excluded.board_location,
            kicad_sheet_name = excluded.kicad_sheet_name,
            connected_lane = excluded.connected_lane,
            notes = excluded.notes
        """,
        (
            template_id,
            instance_name,
            board_location,
            sheet_name,
            refdes_prefix,
            lane,
            package,
            physical_pin,
            "not_started",
            "not_tested",
            notes,
        ),
    )
    return 1


def _cell_id_map(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        row["cell_name"]: int(row["id"])
        for row in conn.execute("SELECT id, cell_name FROM hardware_cell_template")
    }
