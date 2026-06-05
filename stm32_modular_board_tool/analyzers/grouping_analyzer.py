from __future__ import annotations

import hashlib
import sqlite3


def analyze_exact_pinout_groups(conn: sqlite3.Connection, selected_packages: tuple[str, ...]) -> int:
    inserted = 0
    for package_name in selected_packages:
        signatures: dict[str, list[int]] = {}
        mcu_rows = conn.execute(
            """
            SELECT m.id
            FROM mcu m
            JOIN mcu_status s ON s.mcu_id = m.id
            WHERE m.package_name = ?
              AND s.included_in_grouping = 1
            ORDER BY m.part_number
            """,
            (package_name,),
        ).fetchall()
        for row in mcu_rows:
            mcu_id = int(row["id"])
            pins = conn.execute(
                """
                SELECT physical_pin_number, canonical_pin_name
                FROM mcu_package_pin
                WHERE mcu_id = ?
                ORDER BY physical_pin_number
                """,
                (mcu_id,),
            ).fetchall()
            signature = "|".join(f"{pin['physical_pin_number']}={pin['canonical_pin_name']}" for pin in pins)
            digest = hashlib.sha256(signature.encode("utf-8")).hexdigest()
            signatures.setdefault(digest, []).append(mcu_id)

        for index, (digest, mcu_ids) in enumerate(sorted(signatures.items()), start=1):
            conn.execute(
                """
                INSERT INTO pinout_group (
                    package_name, group_level, group_name, hash, mcu_count,
                    compatibility_score, plain_english_summary, engineering_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    package_name,
                    "exact_pinout",
                    f"{package_name}_EXACT_GROUP_{index:03d}",
                    digest,
                    len(mcu_ids),
                    1.0,
                    "MCUs in this group have the same physical pin mapping.",
                    "Use this group for drop-in compatibility checks.",
                ),
            )
            inserted += 1
    conn.commit()
    return inserted
