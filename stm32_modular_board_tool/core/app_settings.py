from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from stm32_modular_board_tool.core.paths import repo_root_from_file


@dataclass(slots=True)
class StoredAppSettings:
    cube_db_path: str = ""
    output_root: str = ""
    packages: list[str] | None = None
    rebuild_database: bool = True
    export_reports: bool = True
    export_kicad: bool = True
    export_firmware: bool = True
    max_mcus: int = 0


def settings_file_path() -> Path:
    return repo_root_from_file() / "app_settings.json"


def load_settings() -> StoredAppSettings:
    path = settings_file_path()
    if not path.exists():
        return StoredAppSettings(
            output_root=str(repo_root_from_file() / "generated"),
            packages=["LQFP64", "LQFP100"],
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        settings = StoredAppSettings(**data)
        if settings.packages is None:
            settings.packages = ["LQFP64", "LQFP100"]
        return settings
    except Exception:
        return StoredAppSettings(
            output_root=str(repo_root_from_file() / "generated"),
            packages=["LQFP64", "LQFP100"],
        )


def save_settings(settings: StoredAppSettings) -> None:
    settings_file_path().write_text(
        json.dumps(asdict(settings), indent=2),
        encoding="utf-8",
    )
