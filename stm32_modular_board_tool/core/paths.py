from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ProjectPaths:
    repo_root: Path
    generated_root: Path
    data_dir: Path
    export_root: Path
    database_path: Path
    database_reports_dir: Path
    pinout_reports_dir: Path
    kicad_exports_dir: Path
    firmware_exports_dir: Path
    guides_dir: Path

    @classmethod
    def from_repo_root(cls, repo_root: Path, output_root: Path | None = None) -> "ProjectPaths":
        repo_root = repo_root.resolve()
        generated_root = (output_root or repo_root / "generated").resolve()
        data_dir = generated_root / "data"
        export_root = generated_root / "exports"
        return cls(
            repo_root=repo_root,
            generated_root=generated_root,
            data_dir=data_dir,
            export_root=export_root,
            database_path=data_dir / "stm32_profiles.sqlite",
            database_reports_dir=export_root / "database_reports",
            pinout_reports_dir=export_root / "pinout_reports",
            kicad_exports_dir=export_root / "kicad_exports",
            firmware_exports_dir=export_root / "firmware_exports",
            guides_dir=export_root / "human_readable_guides",
        )

    def ensure(self) -> None:
        for folder in (
            self.generated_root,
            self.data_dir,
            self.export_root,
            self.database_reports_dir,
            self.pinout_reports_dir,
            self.kicad_exports_dir,
            self.firmware_exports_dir,
            self.guides_dir,
        ):
            folder.mkdir(parents=True, exist_ok=True)


def repo_root_from_file() -> Path:
    return Path(__file__).resolve().parents[2]


def clear_generated_tree(paths: ProjectPaths) -> None:
    repo_root = paths.repo_root.resolve()
    target = paths.generated_root.resolve()
    if target == repo_root:
        raise ValueError("Refusing to clear the repository root")
    if not str(target).lower().startswith(str(repo_root).lower()):
        raise ValueError(f"Refusing to clear a folder outside this repo: {target}")
    if target.exists():
        shutil.rmtree(target)
    paths.ensure()
