from __future__ import annotations

import json
import sqlite3
import struct
import zlib
from datetime import datetime, timezone
from pathlib import Path

from stm32_modular_board_tool.models.constants import CARD_IDS


def export_firmware_files(conn: sqlite3.Connection, export_root: Path, selected_packages: tuple[str, ...]) -> int:
    out = export_root / "firmware_exports"
    out.mkdir(parents=True, exist_ok=True)
    profiles = _build_profiles(conn, selected_packages)
    swd_candidates = [profile for profile in profiles if profile["swdio_lane"] and profile["swclk_lane"]]
    rails = _build_rail_limits(conn, selected_packages)

    (out / "target_profiles_debug.json").write_text(
        json.dumps({"profiles": profiles, "swd_probe_candidates": swd_candidates, "rail_limits": rails}, indent=2),
        encoding="utf-8",
    )
    (out / "target_profile_table.h").write_text(_target_profile_header(), encoding="utf-8")
    (out / "target_profile_table.c").write_text(_target_profile_source(profiles), encoding="utf-8")
    (out / "swd_probe_candidate_table.h").write_text(_swd_header(), encoding="utf-8")
    (out / "swd_probe_candidate_table.c").write_text(_swd_source(swd_candidates), encoding="utf-8")
    (out / "rail_limit_table.h").write_text(_rail_header(), encoding="utf-8")
    (out / "rail_limit_table.c").write_text(_rail_source(rails), encoding="utf-8")

    package_bytes, header = _runtime_package_bytes(profiles, swd_candidates, rails)
    (out / "parent_runtime_profile_package.bin").write_bytes(package_bytes)
    (out / "parent_runtime_profile_package_header.json").write_text(json.dumps(header, indent=2), encoding="utf-8")
    (out / "parent_runtime_profile_package_crc.txt").write_text(f"0x{header['crc32']:08X}\n", encoding="utf-8")
    return 10


def _build_profiles(conn: sqlite3.Connection, selected_packages: tuple[str, ...]) -> list[dict]:
    rows = conn.execute(
        """
        SELECT m.id, m.part_number, m.package_name, m.pin_count,
               b.swdio_pin_name, b.swclk_pin_name, b.nrst_pin_name,
               b.boot0_pin_name, b.uart_boot_tx_pin, b.uart_boot_rx_pin
        FROM mcu m
        JOIN mcu_status s ON s.mcu_id = m.id
        LEFT JOIN mcu_boot_debug_rule b ON b.mcu_id = m.id
        WHERE m.package_name IN ({})
          AND s.included_in_exports = 1
        ORDER BY m.package_name, m.part_number
        """.format(",".join("?" for _ in selected_packages)),
        selected_packages,
    ).fetchall()
    profiles: list[dict] = []
    for row in rows:
        package_name = row["package_name"]
        swdio_lane = _lane_for_pin_name(conn, int(row["id"]), row["swdio_pin_name"])
        swclk_lane = _lane_for_pin_name(conn, int(row["id"]), row["swclk_pin_name"])
        nrst_lane = _lane_for_pin_name(conn, int(row["id"]), row["nrst_pin_name"])
        boot0_lane = _lane_for_pin_name(conn, int(row["id"]), row["boot0_pin_name"])
        uart_tx_lane = _lane_for_pin_name(conn, int(row["id"]), row["uart_boot_tx_pin"])
        uart_rx_lane = _lane_for_pin_name(conn, int(row["id"]), row["uart_boot_rx_pin"])
        profile_crc = zlib.crc32(
            f"{row['part_number']}|{package_name}|{swdio_lane}|{swclk_lane}|{nrst_lane}|{boot0_lane}".encode("utf-8")
        ) & 0xFFFFFFFF
        profiles.append(
            {
                "profile_crc": profile_crc,
                "mcu_profile_id": int(row["id"]),
                "part_number": row["part_number"],
                "package_id": _package_id(package_name),
                "package_name": package_name,
                "card_id": CARD_IDS.get(package_name, 0),
                "vtarget_mv": 3300,
                "vdda_mv": 3300,
                "vbat_mv": 0,
                "current_limit_ma": 50,
                "swdio_lane": swdio_lane or 0,
                "swclk_lane": swclk_lane or 0,
                "nrst_lane": nrst_lane or 0,
                "boot0_lane": boot0_lane or 0,
                "uart_tx_lane": uart_tx_lane or 0,
                "uart_rx_lane": uart_rx_lane or 0,
                "flags": 0,
            }
        )
    return profiles


def _build_rail_limits(conn: sqlite3.Connection, selected_packages: tuple[str, ...]) -> list[dict]:
    rows = conn.execute(
        """
        SELECT m.id AS mcu_id, m.part_number, m.package_name, r.rail_name,
               r.min_mv, r.typ_mv, r.max_mv, r.max_current_ma
        FROM mcu_power_rule r
        JOIN mcu m ON m.id = r.mcu_id
        WHERE m.package_name IN ({})
        ORDER BY m.package_name, m.part_number, r.rail_name
        """.format(",".join("?" for _ in selected_packages)),
        selected_packages,
    ).fetchall()
    return [
        {
            "mcu_profile_id": int(row["mcu_id"]),
            "part_number": row["part_number"],
            "package_name": row["package_name"],
            "rail_name": row["rail_name"],
            "min_mv": row["min_mv"],
            "typ_mv": row["typ_mv"],
            "max_mv": row["max_mv"],
            "max_current_ma": row["max_current_ma"],
        }
        for row in rows
    ]


def _runtime_package_bytes(profiles: list[dict], swd_candidates: list[dict], rails: list[dict]) -> tuple[bytes, dict]:
    payload = {
        "schema_version": 1,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "supported_card_ids": sorted({profile["card_id"] for profile in profiles if profile["card_id"]}),
        "profiles": profiles,
        "swd_probe_candidates": swd_candidates,
        "rail_limits": rails,
        "warnings": [
            "VTARGET must remain off until card ID and profile package validation pass.",
            "Service drivers must remain high-Z until safe probe state.",
        ],
    }
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    crc = zlib.crc32(payload_bytes) & 0xFFFFFFFF
    magic = b"STMPROF1"
    header_bytes = struct.pack("<8sIIII", magic, 1, len(payload_bytes), crc, len(profiles))
    package_bytes = header_bytes + payload_bytes
    header = {
        "magic": magic.decode("ascii"),
        "schema_version": 1,
        "payload_length": len(payload_bytes),
        "crc32": crc,
        "profile_count": len(profiles),
        "binary_header_format": "<8sIIII",
    }
    return package_bytes, header


def _lane_for_pin_name(conn: sqlite3.Connection, mcu_id: int, pin_name: str | None) -> int | None:
    if not pin_name:
        return None
    row = conn.execute(
        """
        SELECT physical_pin_number
        FROM mcu_package_pin
        WHERE mcu_id = ?
          AND UPPER(canonical_pin_name) = UPPER(?)
        LIMIT 1
        """,
        (mcu_id, pin_name),
    ).fetchone()
    if not row:
        return None
    return int(row["physical_pin_number"])


def _package_id(package_name: str) -> int:
    digits = "".join(ch for ch in package_name if ch.isdigit())
    return int(digits or 0)


def _target_profile_header() -> str:
    return """#pragma once
#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint32_t profile_crc;
    uint16_t mcu_profile_id;
    uint16_t package_id;
    uint16_t card_id;
    uint16_t vtarget_mv;
    uint16_t vdda_mv;
    uint16_t vbat_mv;
    uint16_t current_limit_ma;
    uint16_t swdio_lane;
    uint16_t swclk_lane;
    uint16_t nrst_lane;
    uint16_t boot0_lane;
    uint16_t uart_tx_lane;
    uint16_t uart_rx_lane;
    uint16_t flags;
} target_profile_t;

extern const target_profile_t g_target_profiles[];
extern const size_t g_target_profile_count;
"""


def _target_profile_source(profiles: list[dict]) -> str:
    lines = ['#include "target_profile_table.h"', "", "const target_profile_t g_target_profiles[] = {"]
    for profile in profiles:
        lines.append(
            "    { "
            f"0x{profile['profile_crc']:08X}u, {profile['mcu_profile_id']}u, {profile['package_id']}u, "
            f"{profile['card_id']}u, {profile['vtarget_mv']}u, {profile['vdda_mv']}u, {profile['vbat_mv']}u, "
            f"{profile['current_limit_ma']}u, {profile['swdio_lane']}u, {profile['swclk_lane']}u, "
            f"{profile['nrst_lane']}u, {profile['boot0_lane']}u, {profile['uart_tx_lane']}u, "
            f"{profile['uart_rx_lane']}u, {profile['flags']}u }}, /* {profile['part_number']} */"
        )
    lines.extend(["};", "", "const size_t g_target_profile_count = sizeof(g_target_profiles) / sizeof(g_target_profiles[0]);", ""])
    return "\n".join(lines)


def _swd_header() -> str:
    return """#pragma once
#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint16_t package_id;
    uint16_t card_id;
    uint16_t candidate_profile_id;
    uint16_t probe_voltage_mv;
    uint16_t current_limit_ma;
    uint16_t swdio_lane;
    uint16_t swclk_lane;
    uint16_t nrst_lane;
    uint8_t priority;
    uint8_t flags;
} swd_probe_candidate_t;

extern const swd_probe_candidate_t g_swd_probe_candidates[];
extern const size_t g_swd_probe_candidate_count;
"""


def _swd_source(candidates: list[dict]) -> str:
    lines = ['#include "swd_probe_candidate_table.h"', "", "const swd_probe_candidate_t g_swd_probe_candidates[] = {"]
    for index, profile in enumerate(candidates, start=1):
        lines.append(
            "    { "
            f"{profile['package_id']}u, {profile['card_id']}u, {profile['mcu_profile_id']}u, "
            f"{profile['vtarget_mv']}u, {profile['current_limit_ma']}u, {profile['swdio_lane']}u, "
            f"{profile['swclk_lane']}u, {profile['nrst_lane']}u, {index if index < 255 else 255}u, 0u }}, "
            f"/* {profile['part_number']} */"
        )
    lines.extend(["};", "", "const size_t g_swd_probe_candidate_count = sizeof(g_swd_probe_candidates) / sizeof(g_swd_probe_candidates[0]);", ""])
    return "\n".join(lines)


def _rail_header() -> str:
    return """#pragma once
#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint16_t mcu_profile_id;
    uint16_t min_mv;
    uint16_t typ_mv;
    uint16_t max_mv;
    uint16_t max_current_ma;
    char rail_name[12];
} rail_limit_t;

extern const rail_limit_t g_rail_limits[];
extern const size_t g_rail_limit_count;
"""


def _rail_source(rails: list[dict]) -> str:
    lines = ['#include "rail_limit_table.h"', "", "const rail_limit_t g_rail_limits[] = {"]
    for rail in rails:
        name = str(rail["rail_name"] or "VDD")[:11]
        lines.append(
            "    { "
            f"{rail['mcu_profile_id']}u, {rail['min_mv'] or 0}u, {rail['typ_mv'] or 3300}u, "
            f"{rail['max_mv'] or 0}u, {rail['max_current_ma'] or 0}u, \"{name}\" }}, "
            f"/* {rail['part_number']} */"
        )
    lines.extend(["};", "", "const size_t g_rail_limit_count = sizeof(g_rail_limits) / sizeof(g_rail_limits[0]);", ""])
    return "\n".join(lines)
