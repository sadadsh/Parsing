# Project Overview

This project builds a Windows engineering app for a modular STM32 development
parent board. The app imports STM32CubeMX MCU XML files into SQLite, generates
LQFP64/LQFP100 baseline pinouts, maps package pins to package-neutral card
lanes, and exports KiCad and firmware files.

The parent board safety rule is simple:

No target rail turns on before card ID and profile validation.

Cards use passive identity straps only. They do not store the STM32 database or
runtime profiles. The parent STM32H7 owns the MCP Gen-2 HyperBus memory device,
and it loads compact validated runtime packages from that device.
