from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class BuildSettings:
    cube_db_path: Path
    output_root: Path
    selected_packages: tuple[str, ...] = ("LQFP64", "LQFP100")
    rebuild_database: bool = True
    export_reports: bool = True
    export_kicad: bool = True
    export_firmware: bool = True
    max_mcus: int = 0


@dataclass(slots=True)
class SourceArtifact:
    source_type: str
    source_name: str
    source_version: str | None
    file_path: Path
    file_hash_sha256: str
    raw_text: bytes
    notes: str = ""


@dataclass(slots=True)
class PinFunctionRecord:
    function_name: str
    peripheral: str | None = None
    signal: str | None = None
    af_number: str | None = None
    function_class: str | None = None
    priority_rank: int = 100
    source_confidence: float = 0.8


@dataclass(slots=True)
class PinRecord:
    physical_pin_number: int
    canonical_pin_name: str
    electrical_class: str
    functions: list[PinFunctionRecord] = field(default_factory=list)
    source_confidence: float = 0.8


@dataclass(slots=True)
class PowerRuleRecord:
    rail_name: str
    min_mv: int | None
    typ_mv: int | None
    max_mv: int | None
    max_current_ma: int | None = None
    requires_capacitor: bool = False
    capacitor_value_hint: str | None = None
    source_confidence: float = 0.5


@dataclass(slots=True)
class BootDebugRuleRecord:
    swdio_pin_name: str | None = None
    swclk_pin_name: str | None = None
    nrst_pin_name: str | None = None
    boot0_pin_name: str | None = None
    uart_boot_peripheral: str | None = None
    uart_boot_tx_pin: str | None = None
    uart_boot_rx_pin: str | None = None
    usb_dplus_pin: str | None = None
    usb_dminus_pin: str | None = None
    debug_id_expected: str | None = None


@dataclass(slots=True)
class McuRecord:
    part_number: str
    family: str | None
    series: str | None
    core: str | None
    flash_kb: int | None
    ram_kb: int | None
    package_code: str | None
    package_name: str
    pin_count: int
    temperature_grade: str | None
    lifecycle_status: str | None
    source: SourceArtifact
    pins: list[PinRecord] = field(default_factory=list)
    power_rules: list[PowerRuleRecord] = field(default_factory=list)
    boot_debug_rule: BootDebugRuleRecord = field(default_factory=BootDebugRuleRecord)


@dataclass(slots=True)
class BuildResult:
    database_path: Path
    export_root: Path
    imported_mcus: int
    source_files_seen: int
    baseline_pins: int
    lane_requirements: int
    firmware_profiles: int
    warnings: list[str] = field(default_factory=list)
