from __future__ import annotations

import sqlite3


CELL_SPECS = [
    ("USB_C_PD_INPUT_CELL", "power", "Rev A", "USB-C input power", "Accepts USB-C input power.", "USB-C input, protection, and negotiated bus entry.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/usb_c_pd_input_cell.kicad_sch", "UIN", 1, ("VBUS", "GND", "P5V_PARENT")),
    ("CELL_PACK_INPUT_CELL", "power", "Rev A", "Cell pack input", "Accepts battery or external pack input.", "Protected cell-pack input path.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/cell_pack_input_cell.kicad_sch", "JIN", 1, ("VIN", "GND")),
    ("SOURCE_MUX_IDEAL_DIODE_CELL", "power", "Rev A", "Input source mux", "Selects between allowed power sources.", "Ideal-diode or OR-ing source path.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/source_mux_ideal_diode_cell.kicad_sch", "UOR", 1, ("VIN_A", "VIN_B", "VOUT", "GND")),
    ("SYSTEM_BUS_EFUSE_CELL", "power", "Rev A", "System bus eFuse", "Protects the parent system bus.", "Current-limited input protection with fault signaling.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/system_bus_efuse_cell.kicad_sch", "UF", 1, ("VIN", "VOUT", "FAULT_N", "GND")),
    ("PARENT_5V_REGULATOR_CELL", "power", "Rev A", "Parent 5 V regulator", "Creates P5V_PARENT.", "Regulated 5 V parent rail.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/parent_5v_regulator_cell.kicad_sch", "U5V", 1, ("VIN", "P5V_PARENT", "GND")),
    ("PARENT_3V3_REGULATOR_CELL", "power", "Rev A", "Parent 3.3 V regulator", "Creates P3V3_PARENT.", "Regulated 3.3 V parent logic rail.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/parent_3v3_regulator_cell.kicad_sch", "U3V3", 1, ("VIN", "P3V3_PARENT", "GND")),
    ("PROGRAMMABLE_VTARGET_REGULATOR_CELL", "power", "Rev A", "Programmable target rail", "Creates VTARGET_PRE before the load switch.", "Programmable regulator controlled by STM32H7.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/programmable_vtarget_regulator_cell.kicad_sch", "UVT", 1, ("VIN", "VTARGET_PRE", "CTRL", "GND")),
    ("VTARGET_LOAD_SWITCH_CELL", "power", "Rev A", "Target rail safety gate", "Final safety gate for VTARGET.", "High-side load switch or eFuse path with fault output.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/vtarget_load_switch_cell.kicad_sch", "ULS", 1, ("VIN", "VOUT", "EN", "FAULT_N", "IMON", "GND")),
    ("VTARGET_CURRENT_MONITOR_CELL", "power", "Rev A", "Target current monitor", "Measures target current.", "Current sense path for safe probe and fault handling.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/vtarget_current_monitor_cell.kicad_sch", "UIM", 1, ("VTARGET", "IMON", "GND")),
    ("VTARGET_DISCHARGE_CELL", "power", "Rev A", "Target rail discharge", "Discharges VTARGET after shutdown.", "Controlled discharge path for the target rail.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/vtarget_discharge_cell.kicad_sch", "QDIS", 1, ("VTARGET", "DISCH_EN", "GND")),
    ("VDDA_FILTER_CELL", "power", "Rev A", "Analog rail filter", "Filters VDDA_TGT.", "Local or parent analog filter for target analog supply.", "card", "per rail", "Rev A", "kicad/reusable_cells/power_cells/vdda_filter_cell.kicad_sch", "FB", 1, ("VTARGET", "VDDA_TGT", "GND")),
    ("VBAT_SOURCE_SELECT_CELL", "power", "Rev A", "VBAT source select", "Selects target backup rail.", "Controlled backup rail source path.", "parent", "once", "Rev A", "kicad/reusable_cells/power_cells/vbat_source_select_cell.kicad_sch", "UVBAT", 1, ("VBAT_SRC", "VBAT_TGT", "GND")),
    ("VREF_BUFFER_CELL", "power", "Rev A", "Target voltage reference", "Buffers or routes VREF_TGT.", "Voltage reference support for target analog functions.", "parent", "optional", "Rev A", "kicad/reusable_cells/power_cells/vref_buffer_cell.kicad_sch", "UREF", 1, ("VIN", "VREF_TGT", "GND")),
    ("POWER_GOOD_MONITOR_CELL", "power", "Rev A", "Power good monitor", "Reports rail health.", "Comparator or monitor path for rail validity.", "parent", "per rail", "Rev A", "kicad/reusable_cells/power_cells/power_good_monitor_cell.kicad_sch", "UPG", 1, ("RAIL", "PGOOD", "GND")),
    ("INPUT_TVS_CELL", "protection", "Rev A", "Input TVS protection", "Protects input power.", "Transient protection at external power input.", "parent", "per input", "Rev A", "kicad/reusable_cells/protection_cells/input_tvs_cell.kicad_sch", "DTVS", 1, ("VIN", "GND")),
    ("USB_C_ESD_CELL", "protection", "Rev A", "USB-C ESD protection", "Protects USB-C signals.", "ESD diode network for USB-C connector nets.", "parent", "per connector", "Rev A", "kicad/reusable_cells/protection_cells/usb_c_esd_cell.kicad_sch", "DESD", 1, ("USB_DP", "USB_DM", "GND")),
    ("CARD_CONNECTOR_ESD_CELL", "protection", "Rev A", "Card connector ESD", "Protects card connector signals.", "ESD protection for card connector lanes and straps.", "parent", "per bank", "Rev A", "kicad/reusable_cells/protection_cells/card_connector_esd_cell.kicad_sch", "DESD", 1, ("LANE", "GND")),
    ("RAW_LANE_SERIES_PROTECTION_CELL", "protection", "Rev A", "Raw lane series protection", "Adds simple lane protection.", "Series resistor or protection element in raw lane path.", "parent", "per lane", "Rev A", "kicad/reusable_cells/protection_cells/raw_lane_series_protection_cell.kicad_sch", "RLANE", 1, ("LANE_IN", "LANE_OUT")),
    ("SWD_LINE_PROTECTION_CELL", "protection", "Rev A", "SWD line protection", "Protects debug lines.", "Voltage-aware series and ESD protection for SWD.", "parent", "per service", "Rev A", "kicad/reusable_cells/protection_cells/swd_line_protection_cell.kicad_sch", "RSWD", 1, ("SWDIO", "SWCLK", "VTARGET_REF", "GND")),
    ("UART_LINE_PROTECTION_CELL", "protection", "Rev A", "UART line protection", "Protects boot UART lines.", "Series or ESD protection for target UART attach.", "parent", "per service", "Rev A", "kicad/reusable_cells/protection_cells/uart_line_protection_cell.kicad_sch", "RUART", 1, ("UART_TX", "UART_RX", "VTARGET_REF", "GND")),
    ("FAULT_LATCH_CELL", "protection", "Rev A", "Fault latch", "Latches critical faults.", "Hardware latch path for target rail fault shutdown.", "parent", "once", "Rev A", "kicad/reusable_cells/protection_cells/fault_latch_cell.kicad_sch", "UFLT", 1, ("FAULT_IN", "SHUTDOWN", "GND")),
    ("HARDWARE_EMERGENCY_SHUTDOWN_CELL", "protection", "Rev A", "Emergency shutdown", "Forces target rail off.", "Hardware path that can shut down VTARGET without firmware.", "parent", "once", "Rev A", "kicad/reusable_cells/protection_cells/hardware_emergency_shutdown_cell.kicad_sch", "UESD", 1, ("FAULT_IN", "TARGET_PWR_EN", "GND")),
    ("BACKFEED_PREVENTION_CELL", "protection", "Rev A", "Backfeed prevention", "Prevents unwanted target powering.", "Isolation path to avoid powering through IO or service pins.", "parent", "per service", "Rev A", "kicad/reusable_cells/protection_cells/backfeed_prevention_cell.kicad_sch", "QBF", 1, ("IN", "OUT", "VTARGET_REF", "GND")),
    ("PARENT_STM32H7_SWD_CELL", "debug", "Rev A", "Parent STM32H7 SWD", "Programs the parent controller.", "SWD header and protection for the parent MCU.", "parent", "once", "Rev A", "kicad/reusable_cells/debug_cells/parent_stm32h7_swd_cell.kicad_sch", "JDBG", 1, ("SWDIO", "SWCLK", "NRST", "P3V3_PARENT", "GND")),
    ("TARGET_SWD_ATTACH_CELL", "debug", "Rev A", "Target debug attach", "Lets the parent talk to the inserted STM32.", "Voltage-aware SWDIO/SWCLK attach path.", "parent", "per service", "Rev A", "kicad/reusable_cells/debug_cells/target_swd_attach_cell.kicad_sch", "USWD", 1, ("SWDIO_PARENT", "SWCLK_PARENT", "SWDIO_TGT", "SWCLK_TGT", "VTARGET_REF", "GND")),
    ("SWDIO_ATTACH_CELL", "debug", "Rev A", "SWDIO attach", "Connects a selected lane to SWDIO.", "Single signal attach path for SWDIO.", "parent", "per candidate", "Rev A", "kicad/reusable_cells/debug_cells/swdio_attach_cell.kicad_sch", "USWDIO", 1, ("LANE", "SWDIO_TGT", "VTARGET_REF", "GND")),
    ("SWCLK_ATTACH_CELL", "debug", "Rev A", "SWCLK attach", "Connects a selected lane to SWCLK.", "Single signal attach path for SWCLK.", "parent", "per candidate", "Rev A", "kicad/reusable_cells/debug_cells/swclk_attach_cell.kicad_sch", "USWCLK", 1, ("LANE", "SWCLK_TGT", "VTARGET_REF", "GND")),
    ("NRST_SENSE_DRIVE_CELL", "boot_reset", "Rev A", "NRST sense and drive", "Safely controls target reset.", "Open-drain or level-safe target reset driver.", "parent", "per service", "Rev A", "kicad/reusable_cells/boot_reset_cells/nrst_sense_drive_cell.kicad_sch", "UNRST", 1, ("NRST_PARENT", "NRST_TGT", "VTARGET_REF", "GND")),
    ("BOOT0_DRIVE_CELL", "boot_reset", "Rev A", "BOOT0 drive", "Safely controls target BOOT0.", "Level-safe boot mode drive path.", "parent", "per service", "Rev A", "kicad/reusable_cells/boot_reset_cells/boot0_drive_cell.kicad_sch", "UBOOT", 1, ("BOOT0_PARENT", "BOOT0_TGT", "VTARGET_REF", "GND")),
    ("BOOT0_PULL_CELL", "boot_reset", "Rev A", "BOOT0 pull", "Defines default BOOT0 state.", "Passive target boot strap path.", "card", "per target", "Rev A", "kicad/reusable_cells/boot_reset_cells/boot0_pull_cell.kicad_sch", "RBOOT", 1, ("BOOT0_TGT", "GND")),
    ("TARGET_BOOT_UART_ATTACH_CELL", "boot_reset", "Rev A", "Boot UART attach", "Routes boot UART candidates.", "Voltage-aware UART attach path for ROM bootloader.", "parent", "per service", "Rev A", "kicad/reusable_cells/boot_reset_cells/target_boot_uart_attach_cell.kicad_sch", "UUART", 1, ("UART_TX_PARENT", "UART_RX_PARENT", "UART_TX_TGT", "UART_RX_TGT", "VTARGET_REF", "GND")),
    ("RAW_LANE_HEADER_CELL", "raw_lane", "Rev A", "Raw lane header", "Exposes lanes to headers.", "Header access for universal card lanes.", "parent", "per lane", "Rev A", "kicad/reusable_cells/raw_lane_cells/raw_lane_header_cell.kicad_sch", "JLANE", 1, ("CARD_LANE", "GND")),
    ("RAW_LANE_TESTPAD_CELL", "raw_lane", "Rev A", "Raw lane test pad", "Gives each lane a probe point.", "Test point connected to a CARD_LANE_xxx net.", "parent", "per lane", "Rev A", "kicad/reusable_cells/raw_lane_cells/raw_lane_testpad_cell.kicad_sch", "TP", 1, ("CARD_LANE",)),
    ("RAW_LANE_SERIES_RESISTOR_CELL", "raw_lane", "Rev A", "Raw lane series resistor", "Adds configurable lane series point.", "Zero-ohm or small resistor option for raw lane.", "parent", "per lane", "Rev A", "kicad/reusable_cells/raw_lane_cells/raw_lane_series_resistor_cell.kicad_sch", "R", 1, ("LANE_IN", "LANE_OUT")),
    ("RAW_LANE_MATRIX_PLACEHOLDER_CELL", "raw_lane", "Rev B", "Future matrix placeholder", "Leaves room for lane switching.", "Reserved analog or digital lane matrix location.", "parent", "per bank", "Rev B/C", "kicad/reusable_cells/raw_lane_cells/raw_lane_matrix_placeholder_cell.kicad_sch", "UMX", 0, ("LANE_IN", "LANE_OUT")),
    ("CARD_CONNECTOR_MAIN_CELL", "connector", "Rev A", "Main card connector", "Connects parent board to socket card.", "Main 176-lane package-neutral card connector.", "parent", "once", "Rev A", "kicad/reusable_cells/card_connector_cells/card_connector_main_cell.kicad_sch", "J_CARD", 1, ("CARD_LANES", "VTARGET", "GND")),
    ("CARD_PRESENT_STRAP_CELL", "connector", "Rev A", "Card present strap", "Detects card insertion.", "Passive present strap read by parent STM32H7.", "card", "once", "Rev A", "kicad/reusable_cells/card_connector_cells/card_present_strap_cell.kicad_sch", "RPRS", 1, ("CARD_PRESENT_N", "GND")),
    ("PASSIVE_CARD_ID_STRAP_CELL", "connector", "Rev A", "Passive card ID straps", "Identifies card type without memory.", "Resistor strap ID bits read by parent STM32H7.", "card", "once", "Rev A", "kicad/reusable_cells/card_connector_cells/passive_card_id_strap_cell.kicad_sch", "RID", 1, ("CARD_ID_0", "CARD_ID_1", "CARD_ID_2", "CARD_ID_3", "GND")),
    ("CARD_REVISION_STRAP_CELL", "connector", "Rev A", "Card revision straps", "Identifies card revision.", "Passive revision bits for card compatibility checks.", "card", "once", "Rev A", "kicad/reusable_cells/card_connector_cells/card_revision_strap_cell.kicad_sch", "RREV", 1, ("CARD_REV_0", "CARD_REV_1", "GND")),
    ("CARD_LANE_BANK_CELL_001_032", "connector", "Rev A", "Lane bank A", "Routes lanes 001 to 032.", "First bank of universal parent-card lanes.", "parent", "once", "Rev A", "kicad/reusable_cells/card_connector_cells/card_lane_bank_cell_001_032.kicad_sch", "JBA", 1, ("CARD_LANES_A",)),
    ("CARD_LANE_BANK_CELL_033_064", "connector", "Rev A", "Lane bank B", "Routes lanes 033 to 064.", "Second bank of universal parent-card lanes.", "parent", "once", "Rev A", "kicad/reusable_cells/card_connector_cells/card_lane_bank_cell_033_064.kicad_sch", "JBB", 1, ("CARD_LANES_B",)),
    ("CARD_LANE_BANK_CELL_065_100", "connector", "Rev A", "Lane bank C", "Routes lanes 065 to 100.", "Third bank of universal parent-card lanes.", "parent", "once", "Rev A", "kicad/reusable_cells/card_connector_cells/card_lane_bank_cell_065_100.kicad_sch", "JBC", 1, ("CARD_LANES_C",)),
    ("CARD_LANE_BANK_CELL_101_144", "connector", "Rev B", "Lane bank D", "Routes lanes 101 to 144.", "Future lane bank for larger packages.", "parent", "once", "Rev B/C", "kicad/reusable_cells/card_connector_cells/card_lane_bank_cell_101_144.kicad_sch", "JBD", 1, ("CARD_LANES_D",)),
    ("CARD_LANE_BANK_CELL_145_176", "connector", "Rev B", "Lane bank E", "Routes lanes 145 to 176.", "Future lane bank for LQFP176.", "parent", "once", "Rev B/C", "kicad/reusable_cells/card_connector_cells/card_lane_bank_cell_145_176.kicad_sch", "JBE", 1, ("CARD_LANES_E",)),
    ("LQFP64_SOCKET_CELL", "target_socket", "Rev A", "LQFP64 socket", "Accepts LQFP64 STM32 targets.", "Socket footprint and mechanical support for LQFP64.", "card", "per card", "Rev A", "kicad/reusable_cells/target_socket_cells/lqfp64_socket_cell.kicad_sch", "U_TGT", 1, ("PKG64_PINS",)),
    ("LQFP100_SOCKET_CELL", "target_socket", "Rev A", "LQFP100 socket", "Accepts LQFP100 STM32 targets.", "Socket footprint and mechanical support for LQFP100.", "card", "per card", "Rev A", "kicad/reusable_cells/target_socket_cells/lqfp100_socket_cell.kicad_sch", "U_TGT", 1, ("PKG100_PINS",)),
    ("SOCKET_VDD_DECOUPLING_CELL", "target_socket", "Rev A", "Socket VDD decoupling", "Places local target capacitors.", "Local VDD decoupling close to target socket.", "card", "per target", "Rev A", "kicad/reusable_cells/target_socket_cells/socket_vdd_decoupling_cell.kicad_sch", "CVD", 1, ("VTARGET", "GND")),
    ("SOCKET_VDDA_FILTER_CELL", "target_socket", "Rev A", "Socket VDDA filter", "Places local analog filtering.", "Card-local analog rail filter near target pins.", "card", "per target", "Rev A", "kicad/reusable_cells/target_socket_cells/socket_vdda_filter_cell.kicad_sch", "FBA", 1, ("VTARGET", "VDDA_TGT", "GND")),
    ("SOCKET_VCAP_CELL", "target_socket", "Rev A", "Socket VCAP cell", "Places local VCAP capacitors.", "Local regulator capacitor support for VCAP pins.", "card", "per VCAP", "Rev A", "kicad/reusable_cells/target_socket_cells/socket_vcap_cell.kicad_sch", "CVCAP", 1, ("VCAP", "GND")),
    ("SOCKET_HSE_CRYSTAL_CELL", "target_socket", "Rev A", "Socket HSE crystal", "Adds optional high-speed crystal.", "Card-local HSE crystal footprint and load caps.", "card", "optional", "Rev A", "kicad/reusable_cells/target_socket_cells/socket_hse_crystal_cell.kicad_sch", "YHSE", 1, ("OSC_IN", "OSC_OUT", "GND")),
    ("SOCKET_LSE_CRYSTAL_CELL", "target_socket", "Rev A", "Socket LSE crystal", "Adds optional low-speed crystal.", "Card-local LSE crystal footprint and load caps.", "card", "optional", "Rev A", "kicad/reusable_cells/target_socket_cells/socket_lse_crystal_cell.kicad_sch", "YLSE", 1, ("LSE_IN", "LSE_OUT", "GND")),
    ("SOCKET_RAW_FANOUT_CELL", "target_socket", "Rev A", "Socket raw fanout", "Maps socket pins to lanes.", "Package pin raw fanout to CARD_LANE_xxx nets.", "card", "per package", "Rev A", "kicad/reusable_cells/target_socket_cells/socket_raw_fanout_cell.kicad_sch", "NET", 1, ("PKG_PIN_RAW", "CARD_LANE")),
    ("HYPERBUS_MCP_MEMORY_CELL", "memory", "Rev A", "MCP Gen-2 HyperBus memory", "Stores parent runtime profiles.", "S76HL512TC0BHB000 HyperBus NOR Flash and HyperRAM device.", "parent", "once", "Rev A", "kicad/reusable_cells/memory_cells/hyperbus_mcp_memory_cell.kicad_sch", "UMCP", 1, ("OCTOSPI_BUS", "MCP_P3V", "GND")),
    ("OCTOSPI_TERMINATION_CELL", "memory", "Rev A", "OCTOSPI termination", "Supports HyperBus signal integrity.", "Termination and damping options for OCTOSPI/HyperBus.", "parent", "per bus", "Rev A", "kicad/reusable_cells/memory_cells/octospi_termination_cell.kicad_sch", "ROCT", 1, ("OCTOSPI_BUS",)),
    ("PROFILE_PACKAGE_STORAGE_CELL", "memory", "Rev A", "Profile package storage", "Documents NOR Flash partitioning.", "Profile storage map and programming notes.", "parent", "once", "Rev A", "kicad/reusable_cells/memory_cells/profile_package_storage_cell.kicad_sch", "NOTE", 1, ("NOR_FLASH",)),
    ("SCREEN_CONNECTOR_CELL", "ui", "Rev A", "Screen connector", "Connects the front panel display.", "Display connector and interface signals.", "parent", "once", "Rev A", "kicad/reusable_cells/ui_cells/screen_connector_cell.kicad_sch", "JLCD", 1, ("DISPLAY_BUS", "P3V3_PARENT", "GND")),
    ("SCREEN_BACKLIGHT_DRIVER_CELL", "ui", "Rev A", "Screen backlight driver", "Controls LCD backlight.", "PWM or current driver for screen backlight.", "parent", "once", "Rev A", "kicad/reusable_cells/ui_cells/screen_backlight_driver_cell.kicad_sch", "UBL", 1, ("BL_PWM", "LED_A", "LED_K", "GND")),
    ("FRONT_PANEL_BUTTON_CELL", "ui", "Rev A", "Front panel button", "Adds user input buttons.", "Debounced button input cells.", "parent", "per button", "Rev A", "kicad/reusable_cells/ui_cells/front_panel_button_cell.kicad_sch", "SW", 1, ("GPIO", "GND")),
    ("STATUS_LED_CELL", "ui", "Rev A", "Status LED", "Shows board state.", "LED status output for power, fault, or profile state.", "parent", "per status", "Rev A", "kicad/reusable_cells/ui_cells/status_led_cell.kicad_sch", "DLED", 1, ("GPIO", "GND")),
    ("RAIL_TESTPOINT_CELL", "test", "Rev A", "Rail test point", "Exposes rail measurement points.", "Test point for rail verification.", "parent", "per rail", "Rev A", "kicad/reusable_cells/test_cells/rail_testpoint_cell.kicad_sch", "TP", 1, ("RAIL", "GND")),
    ("CURRENT_SENSE_TEST_CELL", "test", "Rev A", "Current sense test", "Verifies current monitor path.", "Test access for current sense output.", "parent", "per monitor", "Rev A", "kicad/reusable_cells/test_cells/current_sense_test_cell.kicad_sch", "TPIM", 1, ("IMON", "GND")),
    ("FAULT_INJECTION_CELL", "test", "Rev A", "Fault injection", "Tests shutdown behavior.", "Controlled way to trigger fault paths.", "parent", "per fault", "Rev A", "kicad/reusable_cells/test_cells/fault_injection_cell.kicad_sch", "JFLT", 1, ("FAULT_IN", "GND")),
    ("CARD_LANE_CONTINUITY_TEST_CELL", "test", "Rev A", "Card lane continuity test", "Checks socket to parent lane continuity.", "Loopback or continuity card support.", "parent", "per bank", "Rev A", "kicad/reusable_cells/test_cells/card_lane_continuity_test_cell.kicad_sch", "JCONT", 1, ("CARD_LANES", "GND")),
]


def seed_hardware_cells(conn: sqlite3.Connection) -> None:
    for spec in CELL_SPECS:
        (
            cell_name,
            category,
            revision,
            plain_name,
            short_purpose,
            technical_purpose,
            location,
            reuse_level,
            rev_support,
            template,
            prefix,
            copy_safe,
            ports,
        ) = spec
        cell_id = conn.execute(
            """
            INSERT INTO hardware_cell_template (
                cell_name, cell_category, cell_revision, plain_english_name,
                short_purpose, technical_purpose, beginner_explanation,
                engineer_notes, location_preference, reuse_level, rev_support,
                kicad_sheet_template, kicad_symbol_prefix, copy_paste_safe,
                verification_method, common_mistakes, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(cell_name) DO UPDATE SET
                cell_category = excluded.cell_category,
                cell_revision = excluded.cell_revision,
                plain_english_name = excluded.plain_english_name,
                short_purpose = excluded.short_purpose,
                technical_purpose = excluded.technical_purpose,
                location_preference = excluded.location_preference,
                reuse_level = excluded.reuse_level,
                rev_support = excluded.rev_support,
                kicad_sheet_template = excluded.kicad_sheet_template,
                kicad_symbol_prefix = excluded.kicad_symbol_prefix,
                copy_paste_safe = excluded.copy_paste_safe,
                status = excluded.status
            RETURNING id
            """,
            (
                cell_name,
                category,
                revision,
                plain_name,
                short_purpose,
                technical_purpose,
                "This reusable cell is copied into the matching board location and renamed by the generated checklist.",
                "Keep this block small, named, and testable.",
                location,
                reuse_level,
                rev_support,
                template,
                prefix,
                copy_safe,
                "Build the cell, check net names, then verify continuity and fault behavior where applicable.",
                "Wrong net renames, missing common ground, and driving target pins before VTARGET is valid.",
                "planned",
            ),
        ).fetchone()["id"]
        conn.execute("DELETE FROM hardware_cell_copy_rule WHERE template_id = ?", (cell_id,))
        conn.execute("DELETE FROM hardware_cell_port WHERE cell_template_id = ?", (cell_id,))
        for port in ports:
            conn.execute(
                """
                INSERT INTO hardware_cell_port (
                    cell_template_id, port_name, port_direction, electrical_type,
                    required, plain_english_description, example_net_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cell_id,
                    port,
                    "bidirectional" if "LANE" in port or "BUS" in port else "passive",
                    "net",
                    1,
                    f"{port} connection for {cell_name}.",
                    port,
                ),
            )
        conn.execute(
            """
            INSERT INTO hardware_cell_copy_rule (
                template_id, copy_group_name, naming_pattern, required_renames,
                allowed_destinations, forbidden_destinations, plain_english_rule
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cell_id,
                f"{cell_name}_COPY_RULE",
                f"{prefix}_xxx",
                "Rename placeholder ports to generated net names.",
                location,
                "Do not place card-local cells on the parent unless the checklist says so.",
                "Copy the reusable cell once for each generated instance and apply the generated net names.",
            ),
        )
