from __future__ import annotations

import sqlite3

from stm32_modular_board_tool.models.constants import lane_name


def generate_lane_requirements(conn: sqlite3.Connection, selected_packages: tuple[str, ...]) -> int:
    inserted = 0
    cell_ids = _cell_id_map(conn)
    for baseline in conn.execute(
        """
        SELECT *
        FROM baseline_pin
        WHERE package_name IN ({})
        ORDER BY package_name, physical_pin_number
        """.format(",".join("?" for _ in selected_packages)),
        selected_packages,
    ).fetchall():
        package_name = baseline["package_name"]
        pin_number = int(baseline["physical_pin_number"])
        lane = lane_name(pin_number)
        inserted += _insert_requirement(
            conn,
            package_name,
            pin_number,
            lane,
            "raw lane continuity",
            "raw_lane",
            1,
            baseline["support_percent"],
            baseline["total_count"],
            cell_ids.get("RAW_LANE_TESTPAD_CELL"),
            "Socket pin maps directly to the same numbered CARD_LANE_xxx net.",
            "Every socket pin must stay inspectable even when the firmware profile is wrong.",
            "Route package raw pin to card connector lane and parent test pad.",
            "Create socket fanout, connector lane, parent header, and test pad.",
            "Open circuit or swapped lane blocks debug and validation.",
            "Continuity test from socket pin to parent raw test pad.",
        )

        electrical_class = baseline["baseline_electrical_class"] or "io"
        if electrical_class == "power":
            inserted += _insert_requirement(
                conn, package_name, pin_number, lane, "local power support", "power", 2,
                baseline["support_percent"], baseline["total_count"], cell_ids.get("SOCKET_VDD_DECOUPLING_CELL"),
                "Power pins need local support on the socket card.",
                "Local capacitors and filters keep target rails stable.",
                "Place decoupling close to the socket card power pins.",
                "Add local cap/filter cells and rail test points.",
                "Poor local power support can cause brownout or target damage.",
                "Measure rail stability at the socket card.",
            )
        elif electrical_class == "ground":
            inserted += _insert_requirement(
                conn, package_name, pin_number, lane, "ground return support", "ground", 2,
                baseline["support_percent"], baseline["total_count"], cell_ids.get("RAIL_TESTPOINT_CELL"),
                "Ground pins need low-impedance return paths.",
                "The parent and target must share a clean reference.",
                "Connect ground pins to card and parent ground with strong return paths.",
                "Add ground stitching and continuity checks.",
                "Weak ground causes false faults and noisy measurements.",
                "Measure continuity and voltage drop under load.",
            )
        elif electrical_class == "debug":
            inserted += _insert_requirement(
                conn, package_name, pin_number, lane, "debug service attach", "debug", 2,
                baseline["support_percent"], baseline["total_count"], cell_ids.get("TARGET_SWD_ATTACH_CELL"),
                "The profile may connect this lane to SWD service hardware.",
                "SWD is used for target identification and recovery.",
                "Keep service attach high-Z until VTARGET is valid.",
                "Route through the SWD protection and attach path.",
                "Early drive can back-power the inserted target.",
                "Probe SWD ID during safe-power state.",
            )
        elif electrical_class == "reset":
            inserted += _insert_requirement(
                conn, package_name, pin_number, lane, "reset service attach", "reset", 2,
                baseline["support_percent"], baseline["total_count"], cell_ids.get("NRST_SENSE_DRIVE_CELL"),
                "The parent needs a safe target reset path.",
                "Reset is required for SWD attach and boot-mode entry.",
                "Use level-safe or open-drain reset control.",
                "Connect through NRST sense/drive cell.",
                "A stuck reset line makes the target look dead.",
                "Drive and release reset while monitoring VTARGET.",
            )
        elif electrical_class == "boot":
            inserted += _insert_requirement(
                conn, package_name, pin_number, lane, "boot mode support", "boot", 2,
                baseline["support_percent"], baseline["total_count"], cell_ids.get("BOOT0_DRIVE_CELL"),
                "The parent may need to place the target in bootloader mode.",
                "BOOT0 control supports UART boot and recovery.",
                "Use passive default strap plus safe drive path.",
                "Connect BOOT0 to pull and drive cells.",
                "Wrong BOOT0 state prevents normal boot.",
                "Verify boot mode before UART boot attempt.",
            )
        elif electrical_class == "oscillator":
            inserted += _insert_requirement(
                conn, package_name, pin_number, lane, "local oscillator option", "oscillator", 3,
                baseline["support_percent"], baseline["total_count"], cell_ids.get("SOCKET_HSE_CRYSTAL_CELL"),
                "Oscillator parts should live on the plug-in card.",
                "Physical distance matters for oscillator startup and stability.",
                "Keep oscillator traces short and local to the socket card.",
                "Add optional HSE/LSE footprints close to package pins.",
                "Long traces can prevent oscillator startup.",
                "Test oscillator startup and load capacitor options.",
            )
    conn.commit()
    return inserted


def _insert_requirement(
    conn: sqlite3.Connection,
    package_name: str,
    physical_pin_number: int,
    lane: str,
    requirement_name: str,
    requirement_class: str,
    priority: int,
    support_percent: float,
    affected_mcu_count: int,
    cell_id: int | None,
    route_strategy: str,
    plain: str,
    routing: str,
    steps: str,
    failure: str,
    verification: str,
) -> int:
    conn.execute(
        """
        INSERT INTO pin_lane_requirement (
            package_name, physical_pin_number, lane_name, requirement_name,
            requirement_class, priority, support_percent, affected_mcu_count,
            hardware_cell_template_id, route_strategy, plain_english_summary,
            why_required, routing_explanation, implementation_steps,
            failure_mode, verification_hint
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            package_name,
            physical_pin_number,
            lane,
            requirement_name,
            requirement_class,
            priority,
            support_percent,
            affected_mcu_count,
            cell_id,
            route_strategy,
            plain,
            plain,
            routing,
            steps,
            failure,
            verification,
        ),
    )
    return 1


def _cell_id_map(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        row["cell_name"]: int(row["id"])
        for row in conn.execute("SELECT id, cell_name FROM hardware_cell_template")
    }
