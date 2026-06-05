from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from stm32_modular_board_tool.models.records import McuRecord


def insert_mcu_record(conn: sqlite3.Connection, record: McuRecord) -> int:
    imported_at = datetime.now(timezone.utc).isoformat()
    source_id = conn.execute(
        """
        INSERT INTO source_artifact (
            source_type, source_name, source_version, file_path,
            file_hash_sha256, imported_at, raw_text, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            record.source.source_type,
            record.source.source_name,
            record.source.source_version,
            str(record.source.file_path),
            record.source.file_hash_sha256,
            imported_at,
            record.source.raw_text,
            record.source.notes,
        ),
    ).lastrowid

    existing = conn.execute(
        "SELECT id FROM mcu WHERE part_number = ?",
        (record.part_number,),
    ).fetchone()
    if existing:
        mcu_id = int(existing["id"])
        conn.execute("DELETE FROM pin_function WHERE mcu_package_pin_id IN (SELECT id FROM mcu_package_pin WHERE mcu_id = ?)", (mcu_id,))
        conn.execute("DELETE FROM mcu_package_pin WHERE mcu_id = ?", (mcu_id,))
        conn.execute("DELETE FROM mcu_power_rule WHERE mcu_id = ?", (mcu_id,))
        conn.execute("DELETE FROM mcu_boot_debug_rule WHERE mcu_id = ?", (mcu_id,))
        conn.execute(
            """
            UPDATE mcu SET
                family = ?, series = ?, core = ?, flash_kb = ?, ram_kb = ?,
                package_code = ?, package_name = ?, pin_count = ?,
                temperature_grade = ?, lifecycle_status = ?,
                plain_english_summary = ?, engineering_notes = ?,
                source_artifact_id = ?
            WHERE id = ?
            """,
            (
                record.family,
                record.series,
                record.core,
                record.flash_kb,
                record.ram_kb,
                record.package_code,
                record.package_name,
                record.pin_count,
                record.temperature_grade,
                record.lifecycle_status,
                f"{record.part_number} in {record.package_name} with {record.pin_count} pins.",
                "Imported from STM32CubeMX XML.",
                source_id,
                mcu_id,
            ),
        )
    else:
        mcu_id = conn.execute(
            """
            INSERT INTO mcu (
                part_number, family, series, core, flash_kb, ram_kb,
                package_code, package_name, pin_count, temperature_grade,
                lifecycle_status, plain_english_summary, engineering_notes,
                source_artifact_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.part_number,
                record.family,
                record.series,
                record.core,
                record.flash_kb,
                record.ram_kb,
                record.package_code,
                record.package_name,
                record.pin_count,
                record.temperature_grade,
                record.lifecycle_status,
                f"{record.part_number} in {record.package_name} with {record.pin_count} pins.",
                "Imported from STM32CubeMX XML.",
                source_id,
            ),
        ).lastrowid

    for pin in record.pins:
        pin_id = conn.execute(
            """
            INSERT INTO mcu_package_pin (
                mcu_id, package_name, physical_pin_number, canonical_pin_name,
                electrical_class, is_power, is_ground, is_boot, is_reset,
                is_debug, is_osc, plain_english_summary, engineering_reason,
                kicad_action_hint, risk_note, verification_hint,
                source_confidence, source_artifact_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mcu_id,
                record.package_name,
                pin.physical_pin_number,
                pin.canonical_pin_name,
                pin.electrical_class,
                1 if pin.electrical_class == "power" else 0,
                1 if pin.electrical_class == "ground" else 0,
                1 if pin.electrical_class == "boot" else 0,
                1 if pin.electrical_class == "reset" else 0,
                1 if pin.electrical_class == "debug" else 0,
                1 if pin.electrical_class == "oscillator" else 0,
                _pin_plain_english(pin.canonical_pin_name, pin.electrical_class),
                _pin_reason(pin.electrical_class),
                _pin_kicad_hint(record.package_name, pin.physical_pin_number),
                _pin_risk_note(pin.electrical_class),
                "Verify continuity from socket pin to raw lane and parent test point.",
                pin.source_confidence,
                source_id,
            ),
        ).lastrowid
        for function in pin.functions:
            conn.execute(
                """
                INSERT INTO pin_function (
                    mcu_package_pin_id, function_name, peripheral, signal,
                    af_number, function_class, priority_rank,
                    plain_english_summary, engineering_reason, source_confidence
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pin_id,
                    function.function_name,
                    function.peripheral,
                    function.signal,
                    function.af_number,
                    function.function_class,
                    function.priority_rank,
                    f"{function.function_name} is available on {pin.canonical_pin_name}.",
                    "Imported signal mapping from the source XML.",
                    function.source_confidence,
                ),
            )

    for rule in record.power_rules:
        conn.execute(
            """
            INSERT INTO mcu_power_rule (
                mcu_id, rail_name, min_mv, typ_mv, max_mv, max_current_ma,
                requires_capacitor, capacitor_value_hint,
                plain_english_summary, engineering_reason, risk_note,
                verification_hint, source_confidence
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mcu_id,
                rule.rail_name,
                rule.min_mv,
                rule.typ_mv,
                rule.max_mv,
                rule.max_current_ma,
                1 if rule.requires_capacitor else 0,
                rule.capacitor_value_hint,
                f"{rule.rail_name} must stay inside the imported voltage limits.",
                "Target rail programming uses this table before power is applied.",
                "Wrong limits can damage the target or hide a board fault.",
                "Measure rail voltage and current during safe probe power.",
                rule.source_confidence,
            ),
        )

    boot = record.boot_debug_rule
    conn.execute(
        """
        INSERT INTO mcu_boot_debug_rule (
            mcu_id, swdio_pin_name, swclk_pin_name, nrst_pin_name,
            boot0_pin_name, uart_boot_peripheral, uart_boot_tx_pin,
            uart_boot_rx_pin, usb_dplus_pin, usb_dminus_pin,
            debug_id_expected, plain_english_summary, engineering_reason,
            verification_hint
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            mcu_id,
            boot.swdio_pin_name,
            boot.swclk_pin_name,
            boot.nrst_pin_name,
            boot.boot0_pin_name,
            boot.uart_boot_peripheral,
            boot.uart_boot_tx_pin,
            boot.uart_boot_rx_pin,
            boot.usb_dplus_pin,
            boot.usb_dminus_pin,
            boot.debug_id_expected,
            "Debug, reset, boot, UART boot, and USB candidate pins.",
            "The parent firmware uses these pins only after profile validation.",
            "Probe SWD at low-current safe power before applying the full profile.",
        ),
    )

    completeness = _completeness_score(record)
    conn.execute(
        """
        INSERT INTO mcu_status (
            mcu_id, import_status, completeness_score, validation_status,
            included_in_grouping, included_in_exports, reason_excluded,
            last_reviewed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(mcu_id) DO UPDATE SET
            import_status = excluded.import_status,
            completeness_score = excluded.completeness_score,
            validation_status = excluded.validation_status,
            included_in_grouping = excluded.included_in_grouping,
            included_in_exports = excluded.included_in_exports,
            reason_excluded = excluded.reason_excluded,
            last_reviewed_at = excluded.last_reviewed_at
        """,
        (
            mcu_id,
            "imported",
            completeness,
            "valid" if completeness >= 0.65 else "needs_review",
            1,
            1 if completeness >= 0.50 else 0,
            None if completeness >= 0.50 else "Low imported data completeness.",
            imported_at,
        ),
    )
    return int(mcu_id)


def clear_analysis_tables(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM pin_lane_requirement")
    conn.execute("DELETE FROM baseline_pin")
    conn.execute("DELETE FROM pinout_group")
    conn.execute("DELETE FROM hardware_cell_instance")


def _completeness_score(record: McuRecord) -> float:
    score = 0.0
    score += 0.25 if record.pin_count and len(record.pins) == record.pin_count else 0.0
    score += 0.20 if record.package_name else 0.0
    score += 0.20 if record.power_rules else 0.0
    score += 0.15 if record.boot_debug_rule.swdio_pin_name and record.boot_debug_rule.swclk_pin_name else 0.0
    score += 0.10 if record.boot_debug_rule.nrst_pin_name else 0.0
    score += 0.10 if record.family or record.series else 0.0
    return round(score, 3)


def _pin_plain_english(pin_name: str, electrical_class: str) -> str:
    if electrical_class == "power":
        return f"{pin_name} is a target power pin and needs local decoupling support."
    if electrical_class == "ground":
        return f"{pin_name} is a target ground pin and must return cleanly to board ground."
    if electrical_class == "debug":
        return f"{pin_name} is used by a debug or programming service."
    if electrical_class == "reset":
        return f"{pin_name} is the target reset pin."
    if electrical_class == "boot":
        return f"{pin_name} selects a boot mode or boot path."
    if electrical_class == "oscillator":
        return f"{pin_name} belongs to an oscillator or clock input path."
    return f"{pin_name} is a package pin mapped to a universal card lane."


def _pin_reason(electrical_class: str) -> str:
    reasons = {
        "power": "Power pins need rail limits, current monitoring, and local capacitors.",
        "ground": "Ground pins define return paths and measurement reference.",
        "debug": "Debug pins are needed for target identification, programming, and recovery.",
        "reset": "Reset must be controllable without back-powering the target.",
        "boot": "Boot mode pins need safe straps or voltage-aware drive.",
        "oscillator": "Oscillator cells belong close to the socket card pins.",
    }
    return reasons.get(electrical_class, "Raw lane continuity keeps the platform debuggable.")


def _pin_kicad_hint(package_name: str, physical_pin_number: int) -> str:
    digits = "".join(ch for ch in package_name if ch.isdigit())
    return (
        f"Route PKG{digits}_PIN_{physical_pin_number:03d}_RAW to "
        f"CARD_LANE_{physical_pin_number:03d}."
    )


def _pin_risk_note(electrical_class: str) -> str:
    risks = {
        "power": "Wrong rail assignment can damage the target.",
        "ground": "Weak ground continuity causes measurement and signaling failures.",
        "debug": "Driving debug pins before VTARGET is valid can back-power the target.",
        "reset": "A reset driver without high-Z behavior can hold the target in reset.",
        "boot": "Wrong boot strap can prevent normal boot or recovery.",
        "oscillator": "Long routing can prevent oscillator startup.",
    }
    return risks.get(electrical_class, "Incorrect lane mapping breaks socket-to-parent continuity.")
