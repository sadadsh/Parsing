from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Callable

from stm32_modular_board_tool.database.repository import insert_mcu_record
from stm32_modular_board_tool.importers.cubemx_file_locator import find_candidate_mcu_xml_files
from stm32_modular_board_tool.importers.cubemx_mcu_importer import CubeMxParseError, parse_mcu_xml

ProgressCallback = Callable[[str], None]


def import_cubemx_database(
    conn: sqlite3.Connection,
    cube_db_path: Path,
    selected_packages: tuple[str, ...],
    max_mcus: int = 0,
    progress: ProgressCallback | None = None,
) -> tuple[int, int, list[str]]:
    warnings: list[str] = []
    files = find_candidate_mcu_xml_files(cube_db_path)
    imported = 0
    selected = set(selected_packages)

    for index, path in enumerate(files, start=1):
        if progress and index % 100 == 0:
            progress(f"Scanned {index} CubeMX XML files...")
        try:
            record = parse_mcu_xml(path)
        except CubeMxParseError as exc:
            if len(warnings) < 50:
                warnings.append(str(exc))
            continue
        except Exception as exc:
            if len(warnings) < 50:
                warnings.append(f"{path.name}: unexpected parse error: {exc}")
            continue

        if record.package_name not in selected:
            continue
        if record.pin_count not in {64, 100}:
            continue

        insert_mcu_record(conn, record)
        imported += 1
        if progress and imported % 25 == 0:
            progress(f"Imported {imported} supported MCUs...")
        if max_mcus and imported >= max_mcus:
            break

    conn.commit()
    return imported, len(files), warnings
