from pathlib import Path

from stm32_modular_board_tool.importers.cubemx_mcu_importer import parse_mcu_xml


def test_parse_lqfp64_fixture() -> None:
    record = parse_mcu_xml(Path("tests/fixtures/STM32F405RGTx.xml"))

    assert record.part_number == "STM32F405RGTx"
    assert record.package_name == "LQFP64"
    assert record.pin_count == 64
    assert record.boot_debug_rule.swdio_pin_name == "PA13"
    assert record.boot_debug_rule.swclk_pin_name == "PA14"
    assert record.boot_debug_rule.nrst_pin_name == "NRST"
    assert record.boot_debug_rule.uart_boot_peripheral == "USART1"


def test_parse_lqfp100_fixture() -> None:
    record = parse_mcu_xml(Path("tests/fixtures/STM32G474VETx.xml"))

    assert record.part_number == "STM32G474VETx"
    assert record.package_name == "LQFP100"
    assert record.pin_count == 100
    assert record.boot_debug_rule.swdio_pin_name == "PA13"
    assert record.boot_debug_rule.swclk_pin_name == "PA14"
