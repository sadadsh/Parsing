from __future__ import annotations

from pathlib import Path
from typing import Callable, Literal

from stm32_modular_board_tool.analyzers.baseline_pinout_analyzer import generate_baseline_pinout
from stm32_modular_board_tool.analyzers.grouping_analyzer import analyze_exact_pinout_groups
from stm32_modular_board_tool.analyzers.hardware_cell_mapper import generate_hardware_cell_instances
from stm32_modular_board_tool.analyzers.lane_requirement_analyzer import generate_lane_requirements
from stm32_modular_board_tool.core.paths import ProjectPaths
from stm32_modular_board_tool.database.connection import connect, initialize_database
from stm32_modular_board_tool.database.repository import clear_analysis_tables
from stm32_modular_board_tool.database.seed_cells import seed_hardware_cells
from stm32_modular_board_tool.exporters.firmware_exporter import export_firmware_files
from stm32_modular_board_tool.exporters.kicad_exporter import export_kicad_files
from stm32_modular_board_tool.exporters.reports_exporter import export_reports
from stm32_modular_board_tool.importers.import_pipeline import import_cubemx_database
from stm32_modular_board_tool.models.records import BuildResult, BuildSettings

ProgressCallback = Callable[[str], None]
BuildMode = Literal["full", "import_only", "export_only"]


def run_project(
    settings: BuildSettings,
    mode: BuildMode = "full",
    progress: ProgressCallback | None = None,
) -> BuildResult:
    paths = ProjectPaths.from_repo_root(_repo_root(), settings.output_root)
    paths.ensure()

    _emit(progress, f"Using output folder: {paths.generated_root}")
    reset_database = mode in {"full", "import_only"} and settings.rebuild_database
    initialize_database(paths.database_path, reset=reset_database)

    warnings: list[str] = []
    imported_mcus = 0
    source_files_seen = 0

    with connect(paths.database_path) as conn:
        _emit(progress, "Seeding reusable hardware cell library...")
        seed_hardware_cells(conn)
        conn.commit()

        should_import = mode in {"full", "import_only"} and (
            settings.rebuild_database or _mcu_count(conn) == 0
        )
        if should_import:
            _emit(progress, f"Importing STM32CubeMX data from: {settings.cube_db_path}")
            imported_mcus, source_files_seen, import_warnings = import_cubemx_database(
                conn,
                settings.cube_db_path,
                settings.selected_packages,
                settings.max_mcus,
                progress,
            )
            warnings.extend(import_warnings)
            _emit(progress, f"Imported {imported_mcus} MCUs from {source_files_seen} candidate XML files.")
        elif mode in {"full", "export_only"}:
            imported_mcus = _mcu_count(conn)
            _emit(progress, f"Using existing database with {imported_mcus} MCUs.")

        if mode == "import_only":
            return BuildResult(
                database_path=paths.database_path,
                export_root=paths.export_root,
                imported_mcus=imported_mcus,
                source_files_seen=source_files_seen,
                baseline_pins=0,
                lane_requirements=0,
                firmware_profiles=0,
                warnings=warnings,
            )

        if _mcu_count(conn) == 0:
            warnings.append("No supported LQFP64/LQFP100 MCUs were imported.")
            return BuildResult(
                database_path=paths.database_path,
                export_root=paths.export_root,
                imported_mcus=0,
                source_files_seen=source_files_seen,
                baseline_pins=0,
                lane_requirements=0,
                firmware_profiles=0,
                warnings=warnings,
            )

        _emit(progress, "Clearing previous analysis tables...")
        clear_analysis_tables(conn)
        conn.commit()

        _emit(progress, "Analyzing exact pinout groups...")
        analyze_exact_pinout_groups(conn, settings.selected_packages)

        _emit(progress, "Generating baseline pinouts...")
        baseline_pins = generate_baseline_pinout(conn, settings.selected_packages)

        _emit(progress, "Generating lane requirements...")
        lane_requirements = generate_lane_requirements(conn, settings.selected_packages)

        _emit(progress, "Generating reusable hardware cell instances...")
        generate_hardware_cell_instances(conn)

        if settings.export_reports:
            _emit(progress, "Exporting reports...")
            export_reports(conn, paths.export_root, settings.selected_packages)
        if settings.export_kicad:
            _emit(progress, "Exporting KiCad handoff files...")
            export_kicad_files(conn, paths.export_root, settings.selected_packages)
        firmware_profiles = _exportable_mcu_count(conn)
        if settings.export_firmware:
            _emit(progress, "Exporting firmware tables and runtime package...")
            export_firmware_files(conn, paths.export_root, settings.selected_packages)

        _emit(progress, "Build finished.")
        return BuildResult(
            database_path=paths.database_path,
            export_root=paths.export_root,
            imported_mcus=imported_mcus,
            source_files_seen=source_files_seen,
            baseline_pins=baseline_pins,
            lane_requirements=lane_requirements,
            firmware_profiles=firmware_profiles,
            warnings=warnings,
        )


def read_dashboard_stats(database_path: Path) -> dict[str, int]:
    if not database_path.exists():
        return {
            "mcu_count": 0,
            "lqfp64_count": 0,
            "lqfp100_count": 0,
            "baseline_pin_count": 0,
            "lane_requirement_count": 0,
            "hardware_cell_count": 0,
        }
    with connect(database_path) as conn:
        return {
            "mcu_count": _mcu_count(conn),
            "lqfp64_count": _count(conn, "SELECT COUNT(*) FROM mcu WHERE package_name = 'LQFP64'"),
            "lqfp100_count": _count(conn, "SELECT COUNT(*) FROM mcu WHERE package_name = 'LQFP100'"),
            "baseline_pin_count": _count(conn, "SELECT COUNT(*) FROM baseline_pin"),
            "lane_requirement_count": _count(conn, "SELECT COUNT(*) FROM pin_lane_requirement"),
            "hardware_cell_count": _count(conn, "SELECT COUNT(*) FROM hardware_cell_template"),
        }


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _mcu_count(conn) -> int:
    return _count(conn, "SELECT COUNT(*) FROM mcu")


def _exportable_mcu_count(conn) -> int:
    return _count(
        conn,
        """
        SELECT COUNT(*)
        FROM mcu m
        JOIN mcu_status s ON s.mcu_id = m.id
        WHERE s.included_in_exports = 1
        """,
    )


def _count(conn, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0] or 0)


def _emit(progress: ProgressCallback | None, message: str) -> None:
    if progress:
        progress(message)
