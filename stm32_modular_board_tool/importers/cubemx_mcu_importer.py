from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from stm32_modular_board_tool.models.constants import normalize_package_name
from stm32_modular_board_tool.models.records import (
    BootDebugRuleRecord,
    McuRecord,
    PinFunctionRecord,
    PinRecord,
    PowerRuleRecord,
    SourceArtifact,
)


class CubeMxParseError(ValueError):
    pass


def parse_mcu_xml(path: Path) -> McuRecord:
    raw = path.read_bytes()
    source = SourceArtifact(
        source_type="STM32CubeMX",
        source_name=path.name,
        source_version=None,
        file_path=path,
        file_hash_sha256=hashlib.sha256(raw).hexdigest(),
        raw_text=raw,
        notes="Imported from selected CubeMX database folder.",
    )

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise CubeMxParseError(f"{path.name}: XML parse failed: {exc}") from exc

    root_attrs = _casefold_attrs(root.attrib)
    part_number = _clean_part_number(
        _first_attr(root_attrs, "refname", "name", "partnumber", "mcu", "product")
        or path.stem
    )
    if not part_number.upper().startswith("STM32"):
        raise CubeMxParseError(f"{path.name}: not an STM32 MCU XML")

    pin_elements = list(_iter_pin_elements(root))
    pins = [_parse_pin(pin_element) for pin_element in pin_elements]
    pins = [pin for pin in pins if pin.physical_pin_number > 0]
    pins.sort(key=lambda item: item.physical_pin_number)
    if not pins:
        raise CubeMxParseError(f"{path.name}: no physical pins found")

    pin_count = _infer_pin_count(root_attrs, pins)
    package_name = normalize_package_name(
        _first_attr(root_attrs, "package", "packagename", "packagecode"),
        pin_count,
    )
    if not package_name:
        raise CubeMxParseError(f"{path.name}: package name could not be inferred")

    boot_debug = _derive_boot_debug_rule(pins)
    power_rules = _parse_power_rules(root)
    if not power_rules:
        power_rules = [
            PowerRuleRecord(
                rail_name="VDD",
                min_mv=None,
                typ_mv=3300,
                max_mv=None,
                max_current_ma=None,
                source_confidence=0.1,
            )
        ]

    return McuRecord(
        part_number=part_number,
        family=_first_attr(root_attrs, "family", "familyname"),
        series=_first_attr(root_attrs, "series", "line", "mculine"),
        core=_first_attr(root_attrs, "core", "corename"),
        flash_kb=_parse_kb(_first_attr(root_attrs, "flash", "flashsize", "flash_kb")),
        ram_kb=_parse_kb(_first_attr(root_attrs, "ram", "ramsize", "ram_kb", "sram")),
        package_code=_first_attr(root_attrs, "packagecode", "package"),
        package_name=package_name,
        pin_count=pin_count,
        temperature_grade=_first_attr(root_attrs, "temperature", "temperaturegrade"),
        lifecycle_status=_first_attr(root_attrs, "status", "lifecycle", "lifecyclestatus"),
        source=source,
        pins=pins,
        power_rules=power_rules,
        boot_debug_rule=boot_debug,
    )


def _parse_pin(element: ET.Element) -> PinRecord:
    attrs = _casefold_attrs(element.attrib)
    position = _parse_int(
        _first_attr(attrs, "position", "pinnumber", "number", "pin", "index")
    )
    name = (
        _first_attr(attrs, "name", "pinname", "signalname")
        or f"PIN_{position:03d}"
    ).strip()
    functions = _parse_pin_functions(element)
    electrical_class = _classify_pin(name, functions)
    return PinRecord(
        physical_pin_number=position or 0,
        canonical_pin_name=name,
        electrical_class=electrical_class,
        functions=functions,
        source_confidence=0.85,
    )


def _parse_pin_functions(element: ET.Element) -> list[PinFunctionRecord]:
    results: list[PinFunctionRecord] = []
    seen: set[str] = set()
    for child in element.iter():
        if child is element:
            continue
        local_name = _local_name(child.tag).lower()
        attrs = _casefold_attrs(child.attrib)
        if local_name not in {"signal", "function", "alternatefunction", "mode", "specificparameter"}:
            continue
        function_name = _first_attr(attrs, "name", "signal", "value", "afname", "instance")
        if not function_name:
            continue
        function_name = function_name.strip()
        if not function_name or function_name in seen:
            continue
        seen.add(function_name)
        peripheral, signal = _split_function_name(function_name)
        results.append(
            PinFunctionRecord(
                function_name=function_name,
                peripheral=peripheral,
                signal=signal,
                af_number=_first_attr(attrs, "af", "afnumber", "alternate", "alternatefunction"),
                function_class=_classify_function(function_name),
                priority_rank=_function_priority(function_name),
                source_confidence=0.8,
            )
        )
    return results


def _parse_power_rules(root: ET.Element) -> list[PowerRuleRecord]:
    rules: list[PowerRuleRecord] = []
    seen: set[tuple[str, int | None, int | None]] = set()
    for element in root.iter():
        attrs = _casefold_attrs(element.attrib)
        tag = _local_name(element.tag).lower()
        if "voltage" not in tag and not {"min", "max"}.issubset(attrs):
            continue
        min_mv = _parse_mv(_first_attr(attrs, "min", "minimum", "vmin", "minvoltage"))
        max_mv = _parse_mv(_first_attr(attrs, "max", "maximum", "vmax", "maxvoltage"))
        typ_mv = _parse_mv(_first_attr(attrs, "typ", "typical", "nominal", "default"))
        if min_mv is None and max_mv is None and typ_mv is None:
            continue
        rail = _first_attr(attrs, "name", "rail", "supply", "id") or "VDD"
        key = (rail, min_mv, max_mv)
        if key in seen:
            continue
        seen.add(key)
        rules.append(
            PowerRuleRecord(
                rail_name=rail,
                min_mv=min_mv,
                typ_mv=typ_mv or 3300,
                max_mv=max_mv,
                max_current_ma=None,
                requires_capacitor=False,
                source_confidence=0.6,
            )
        )
    return rules


def _derive_boot_debug_rule(pins: list[PinRecord]) -> BootDebugRuleRecord:
    rule = BootDebugRuleRecord()
    uart_tx_by_peripheral: dict[str, str] = {}
    uart_rx_by_peripheral: dict[str, str] = {}

    for pin in pins:
        name_upper = pin.canonical_pin_name.upper()
        all_functions = " ".join(function.function_name.upper() for function in pin.functions)
        combined = f"{name_upper} {all_functions}"

        if "SWDIO" in combined or "JTMS" in combined:
            rule.swdio_pin_name = rule.swdio_pin_name or pin.canonical_pin_name
        if "SWCLK" in combined or "JTCK" in combined:
            rule.swclk_pin_name = rule.swclk_pin_name or pin.canonical_pin_name
        if name_upper == "NRST" or "NRST" in combined:
            rule.nrst_pin_name = rule.nrst_pin_name or pin.canonical_pin_name
        if name_upper == "BOOT0" or "BOOT0" in combined:
            rule.boot0_pin_name = rule.boot0_pin_name or pin.canonical_pin_name
        if "USB" in combined and ("DP" in combined or "D+" in combined):
            rule.usb_dplus_pin = rule.usb_dplus_pin or pin.canonical_pin_name
        if "USB" in combined and ("DM" in combined or "D-" in combined):
            rule.usb_dminus_pin = rule.usb_dminus_pin or pin.canonical_pin_name

        for function in pin.functions:
            fname = function.function_name.upper()
            peripheral, signal = _split_function_name(fname)
            if not peripheral or not signal:
                continue
            if not (peripheral.startswith("USART") or peripheral.startswith("UART")):
                continue
            if signal.endswith("TX") or signal == "TX":
                uart_tx_by_peripheral.setdefault(peripheral, pin.canonical_pin_name)
            if signal.endswith("RX") or signal == "RX":
                uart_rx_by_peripheral.setdefault(peripheral, pin.canonical_pin_name)

    for peripheral in sorted(uart_tx_by_peripheral):
        if peripheral in uart_rx_by_peripheral:
            rule.uart_boot_peripheral = peripheral
            rule.uart_boot_tx_pin = uart_tx_by_peripheral[peripheral]
            rule.uart_boot_rx_pin = uart_rx_by_peripheral[peripheral]
            break
    return rule


def _iter_pin_elements(root: ET.Element):
    for element in root.iter():
        if _local_name(element.tag).lower() == "pin":
            yield element


def _infer_pin_count(root_attrs: dict[str, str], pins: list[PinRecord]) -> int:
    for key in ("pincount", "pins", "ios"):
        count = _parse_int(root_attrs.get(key))
        if count and count in (48, 64, 100, 144, 176):
            return count
    package = _first_attr(root_attrs, "package", "packagename", "packagecode") or ""
    match = re.search(r"(?:LQFP|QFP|TQFP)\D*(48|64|100|144|176)", package.upper())
    if match:
        return int(match.group(1))
    max_position = max((pin.physical_pin_number for pin in pins), default=0)
    if max_position in (48, 64, 100, 144, 176):
        return max_position
    return len({pin.physical_pin_number for pin in pins})


def _classify_pin(pin_name: str, functions: list[PinFunctionRecord]) -> str:
    text = f"{pin_name} {' '.join(function.function_name for function in functions)}".upper()
    name = pin_name.upper()
    if name in {"VSS", "VSSA", "VREF-", "VREFN", "EP", "PAD"} or name.startswith("VSS"):
        return "ground"
    if name in {"VDD", "VDDA", "VDDIO", "VDDUSB", "VBAT", "VREF+", "VREFP"} or name.startswith("VDD"):
        return "power"
    if "NRST" in text:
        return "reset"
    if "BOOT0" in text or name == "BOOT0":
        return "boot"
    if "SWDIO" in text or "SWCLK" in text or "SWO" in text or "JTMS" in text or "JTCK" in text:
        return "debug"
    if "OSC" in text or "HSE" in text or "LSE" in text or name in {"PH0", "PH1", "PC14", "PC15"}:
        return "oscillator"
    if "VCAP" in text:
        return "power"
    return "io"


def _classify_function(function_name: str) -> str:
    text = function_name.upper()
    if "SWD" in text or "JTAG" in text or "JTMS" in text or "JTCK" in text:
        return "debug"
    if "USART" in text or "UART" in text:
        return "uart"
    if "USB" in text:
        return "usb"
    if "OSC" in text or "HSE" in text or "LSE" in text:
        return "oscillator"
    if "BOOT" in text:
        return "boot"
    if "NRST" in text:
        return "reset"
    return "peripheral"


def _function_priority(function_name: str) -> int:
    cls = _classify_function(function_name)
    return {
        "debug": 1,
        "reset": 2,
        "boot": 3,
        "uart": 10,
        "usb": 20,
        "oscillator": 30,
    }.get(cls, 100)


def _split_function_name(function_name: str) -> tuple[str | None, str | None]:
    cleaned = function_name.replace("-", "_").replace("/", "_")
    parts = [part for part in cleaned.split("_") if part]
    if len(parts) >= 2:
        return parts[0], parts[-1]
    return None, function_name


def _casefold_attrs(attrs: dict[str, str]) -> dict[str, str]:
    return {key.lower(): value for key, value in attrs.items()}


def _first_attr(attrs: dict[str, str], *names: str) -> str | None:
    for name in names:
        value = attrs.get(name.lower())
        if value not in (None, ""):
            return str(value)
    return None


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _clean_part_number(value: str) -> str:
    value = value.strip()
    value = re.sub(r"\.xml$", "", value, flags=re.IGNORECASE)
    value = value.replace("(", "").replace(")", "")
    return value


def _parse_int(value: str | None) -> int | None:
    if value is None:
        return None
    match = re.search(r"\d+", str(value))
    return int(match.group(0)) if match else None


def _parse_kb(value: str | None) -> int | None:
    if not value:
        return None
    text = str(value).strip().lower()
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    if not match:
        return None
    number = float(match.group(1))
    if "mb" in text or "mbyte" in text:
        return int(number * 1024)
    return int(number)


def _parse_mv(value: str | None) -> int | None:
    if value is None:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)", str(value))
    if not match:
        return None
    number = float(match.group(1))
    if number <= 10.0:
        return int(round(number * 1000))
    return int(round(number))
