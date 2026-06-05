# STM32 Modular Board Tool

Fresh Python/PyQt6 project for the modular STM32 parent board plan.

This app is meant to be run from a small Windows UI, not from command-line
flags. Use `launch_gui.pyw` or double-click `Launch STM32 Tool.bat`.

## What This Builds

- A local SQLite engineering database: `generated/data/stm32_profiles.sqlite`
- STM32CubeMX MCU XML import from a folder you choose in the UI
- LQFP64 and LQFP100 baseline pinout analysis
- 176 universal `CARD_LANE_xxx` lane mapping
- Reusable hardware-cell catalog
- KiCad CSV/Markdown exports
- Firmware C table exports
- Compact parent runtime profile package binary

## First Run

1. Double-click `Install Dependencies.bat`.
2. Double-click `Launch STM32 Tool.bat`.
3. In the UI, choose your STM32CubeMX database folder.
4. Click `Run Full Build`.

Typical STM32CubeMX database folders look like:

- `C:\Program Files\STMicroelectronics\STM32Cube\STM32CubeMX\db`
- `C:\Users\<you>\STM32Cube\Repository`

The importer searches recursively for STM32 MCU XML files.

## Generated Outputs

All generated files are under `generated/`:

- `generated/data`
- `generated/exports/database_reports`
- `generated/exports/pinout_reports`
- `generated/exports/kicad_exports`
- `generated/exports/firmware_exports`
- `generated/exports/human_readable_guides`

The UI has a `Clear Generated Files` button. It only clears this project's
`generated/` folder.

## Scope Of This Version

This is a practical engineering scaffold:

- It imports MCU XML data using tolerant parsing because CubeMX XML fields vary.
- It does not use card EEPROM or card-side profile storage.
- It keeps SQLite on the PC side only.
- It exports compact firmware/runtime data for the parent STM32H7.
- It reserves 176 package-neutral lanes for future LQFP176 scaling.

You can extend the importer and analyzers as you add exact ST database formats,
manual review workflows, and KiCad template files.
