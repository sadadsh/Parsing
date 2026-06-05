from pathlib import Path

from stm32_modular_board_tool.core.project_runner import run_project
from stm32_modular_board_tool.models.records import BuildSettings


def test_full_project_run_exports_files(tmp_path: Path) -> None:
    settings = BuildSettings(
        cube_db_path=Path("tests/fixtures"),
        output_root=tmp_path / "generated",
        selected_packages=("LQFP64", "LQFP100"),
        rebuild_database=True,
        export_reports=True,
        export_kicad=True,
        export_firmware=True,
    )

    result = run_project(settings)

    assert result.imported_mcus == 2
    assert result.baseline_pins > 0
    assert result.lane_requirements > 0
    assert result.firmware_profiles == 2
    assert result.database_path.exists()
    assert (result.export_root / "firmware_exports" / "parent_runtime_profile_package.bin").exists()
    assert (result.export_root / "kicad_exports" / "parent_board_card_connector_pinout.csv").exists()
