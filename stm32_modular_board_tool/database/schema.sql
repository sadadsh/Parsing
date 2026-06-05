PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS source_artifact (
    id INTEGER PRIMARY KEY,
    source_type TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_version TEXT,
    file_path TEXT,
    file_hash_sha256 TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    raw_text BLOB,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS mcu (
    id INTEGER PRIMARY KEY,
    part_number TEXT NOT NULL UNIQUE,
    family TEXT,
    series TEXT,
    core TEXT,
    flash_kb INTEGER,
    ram_kb INTEGER,
    package_code TEXT,
    package_name TEXT,
    pin_count INTEGER,
    temperature_grade TEXT,
    lifecycle_status TEXT,
    plain_english_summary TEXT,
    engineering_notes TEXT,
    source_artifact_id INTEGER,
    FOREIGN KEY(source_artifact_id) REFERENCES source_artifact(id)
);

CREATE TABLE IF NOT EXISTS mcu_package_pin (
    id INTEGER PRIMARY KEY,
    mcu_id INTEGER NOT NULL,
    package_name TEXT NOT NULL,
    physical_pin_number INTEGER NOT NULL,
    canonical_pin_name TEXT,
    electrical_class TEXT,
    is_power INTEGER DEFAULT 0,
    is_ground INTEGER DEFAULT 0,
    is_boot INTEGER DEFAULT 0,
    is_reset INTEGER DEFAULT 0,
    is_debug INTEGER DEFAULT 0,
    is_osc INTEGER DEFAULT 0,
    plain_english_summary TEXT,
    engineering_reason TEXT,
    kicad_action_hint TEXT,
    risk_note TEXT,
    verification_hint TEXT,
    source_confidence REAL DEFAULT 1.0,
    source_artifact_id INTEGER,
    UNIQUE(mcu_id, physical_pin_number),
    FOREIGN KEY(mcu_id) REFERENCES mcu(id),
    FOREIGN KEY(source_artifact_id) REFERENCES source_artifact(id)
);

CREATE TABLE IF NOT EXISTS pin_function (
    id INTEGER PRIMARY KEY,
    mcu_package_pin_id INTEGER NOT NULL,
    function_name TEXT NOT NULL,
    peripheral TEXT,
    signal TEXT,
    af_number TEXT,
    function_class TEXT,
    priority_rank INTEGER,
    plain_english_summary TEXT,
    engineering_reason TEXT,
    source_confidence REAL DEFAULT 1.0,
    FOREIGN KEY(mcu_package_pin_id) REFERENCES mcu_package_pin(id)
);

CREATE TABLE IF NOT EXISTS mcu_power_rule (
    id INTEGER PRIMARY KEY,
    mcu_id INTEGER NOT NULL,
    rail_name TEXT NOT NULL,
    min_mv INTEGER,
    typ_mv INTEGER,
    max_mv INTEGER,
    max_current_ma INTEGER,
    requires_capacitor INTEGER DEFAULT 0,
    capacitor_value_hint TEXT,
    plain_english_summary TEXT,
    engineering_reason TEXT,
    risk_note TEXT,
    verification_hint TEXT,
    source_confidence REAL DEFAULT 0.0,
    FOREIGN KEY(mcu_id) REFERENCES mcu(id)
);

CREATE TABLE IF NOT EXISTS mcu_boot_debug_rule (
    id INTEGER PRIMARY KEY,
    mcu_id INTEGER NOT NULL UNIQUE,
    swdio_pin_name TEXT,
    swclk_pin_name TEXT,
    nrst_pin_name TEXT,
    boot0_pin_name TEXT,
    uart_boot_peripheral TEXT,
    uart_boot_tx_pin TEXT,
    uart_boot_rx_pin TEXT,
    usb_dplus_pin TEXT,
    usb_dminus_pin TEXT,
    debug_id_expected TEXT,
    plain_english_summary TEXT,
    engineering_reason TEXT,
    verification_hint TEXT,
    FOREIGN KEY(mcu_id) REFERENCES mcu(id)
);

CREATE TABLE IF NOT EXISTS pinout_group (
    id INTEGER PRIMARY KEY,
    package_name TEXT NOT NULL,
    group_level TEXT NOT NULL,
    group_name TEXT NOT NULL,
    hash TEXT NOT NULL,
    mcu_count INTEGER NOT NULL,
    compatibility_score REAL,
    plain_english_summary TEXT,
    engineering_notes TEXT
);

CREATE TABLE IF NOT EXISTS baseline_pin (
    id INTEGER PRIMARY KEY,
    package_name TEXT NOT NULL,
    group_id INTEGER,
    physical_pin_number INTEGER NOT NULL,
    baseline_pin_name TEXT,
    baseline_electrical_class TEXT,
    baseline_function_summary TEXT,
    support_count INTEGER NOT NULL,
    total_count INTEGER NOT NULL,
    support_percent REAL NOT NULL,
    conflict_count INTEGER NOT NULL,
    priority_class TEXT,
    plain_english_summary TEXT,
    kicad_action_hint TEXT,
    risk_note TEXT,
    UNIQUE(package_name, physical_pin_number),
    FOREIGN KEY(group_id) REFERENCES pinout_group(id)
);

CREATE TABLE IF NOT EXISTS pin_lane_requirement (
    id INTEGER PRIMARY KEY,
    package_name TEXT NOT NULL,
    physical_pin_number INTEGER NOT NULL,
    lane_name TEXT NOT NULL,
    requirement_name TEXT NOT NULL,
    requirement_class TEXT,
    priority INTEGER NOT NULL,
    support_percent REAL,
    affected_mcu_count INTEGER,
    hardware_cell_template_id INTEGER,
    route_strategy TEXT,
    plain_english_summary TEXT,
    why_required TEXT,
    routing_explanation TEXT,
    implementation_steps TEXT,
    failure_mode TEXT,
    verification_hint TEXT,
    FOREIGN KEY(hardware_cell_template_id) REFERENCES hardware_cell_template(id)
);

CREATE TABLE IF NOT EXISTS hardware_cell_template (
    id INTEGER PRIMARY KEY,
    cell_name TEXT NOT NULL UNIQUE,
    cell_category TEXT NOT NULL,
    cell_revision TEXT NOT NULL,
    plain_english_name TEXT NOT NULL,
    short_purpose TEXT NOT NULL,
    technical_purpose TEXT NOT NULL,
    beginner_explanation TEXT,
    engineer_notes TEXT,
    location_preference TEXT NOT NULL,
    reuse_level TEXT NOT NULL,
    rev_support TEXT NOT NULL,
    kicad_sheet_template TEXT,
    kicad_symbol_prefix TEXT,
    copy_paste_safe INTEGER DEFAULT 0,
    verification_method TEXT,
    common_mistakes TEXT,
    status TEXT DEFAULT 'planned'
);

CREATE TABLE IF NOT EXISTS hardware_cell_port (
    id INTEGER PRIMARY KEY,
    cell_template_id INTEGER NOT NULL,
    port_name TEXT NOT NULL,
    port_direction TEXT NOT NULL,
    electrical_type TEXT NOT NULL,
    required INTEGER DEFAULT 1,
    plain_english_description TEXT,
    example_net_name TEXT,
    FOREIGN KEY(cell_template_id) REFERENCES hardware_cell_template(id)
);

CREATE TABLE IF NOT EXISTS hardware_cell_instance (
    id INTEGER PRIMARY KEY,
    template_id INTEGER NOT NULL,
    instance_name TEXT NOT NULL UNIQUE,
    board_location TEXT NOT NULL,
    kicad_sheet_name TEXT,
    kicad_refdes_prefix TEXT,
    connected_lane TEXT,
    connected_pin_package TEXT,
    connected_physical_pin INTEGER,
    implementation_status TEXT DEFAULT 'not_started',
    verification_status TEXT DEFAULT 'not_tested',
    notes TEXT,
    FOREIGN KEY(template_id) REFERENCES hardware_cell_template(id)
);

CREATE TABLE IF NOT EXISTS hardware_cell_copy_rule (
    id INTEGER PRIMARY KEY,
    template_id INTEGER NOT NULL,
    copy_group_name TEXT NOT NULL,
    naming_pattern TEXT NOT NULL,
    required_renames TEXT,
    allowed_destinations TEXT,
    forbidden_destinations TEXT,
    plain_english_rule TEXT,
    FOREIGN KEY(template_id) REFERENCES hardware_cell_template(id)
);

CREATE TABLE IF NOT EXISTS manual_change_log (
    id INTEGER PRIMARY KEY,
    change_type TEXT NOT NULL,
    target_table TEXT NOT NULL,
    target_id INTEGER,
    field_name TEXT,
    old_value TEXT,
    new_value TEXT,
    reason TEXT NOT NULL,
    source_reference TEXT,
    edited_by TEXT,
    reviewed_by TEXT,
    created_at TEXT NOT NULL,
    approved_at TEXT,
    status TEXT DEFAULT 'pending'
);

CREATE TABLE IF NOT EXISTS mcu_status (
    id INTEGER PRIMARY KEY,
    mcu_id INTEGER NOT NULL UNIQUE,
    import_status TEXT NOT NULL,
    completeness_score REAL,
    validation_status TEXT,
    included_in_grouping INTEGER DEFAULT 1,
    included_in_exports INTEGER DEFAULT 1,
    reason_excluded TEXT,
    last_reviewed_at TEXT,
    FOREIGN KEY(mcu_id) REFERENCES mcu(id)
);

CREATE INDEX IF NOT EXISTS idx_mcu_package ON mcu(package_name);
CREATE INDEX IF NOT EXISTS idx_pin_package_pin ON mcu_package_pin(package_name, physical_pin_number);
CREATE INDEX IF NOT EXISTS idx_pin_function_name ON pin_function(function_name);
