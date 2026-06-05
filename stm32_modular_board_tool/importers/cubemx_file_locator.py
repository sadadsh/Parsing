from __future__ import annotations

from pathlib import Path


def find_candidate_mcu_xml_files(cube_db_path: Path) -> list[Path]:
    if not cube_db_path.exists() or not cube_db_path.is_dir():
        raise FileNotFoundError(f"CubeMX database folder does not exist: {cube_db_path}")

    candidates: list[Path] = []
    for path in cube_db_path.rglob("*.xml"):
        name = path.name.upper()
        parent_text = str(path.parent).upper()
        if name.startswith("STM32") or "\\MCU" in parent_text or "/MCU" in parent_text:
            candidates.append(path)
    return sorted(candidates)
