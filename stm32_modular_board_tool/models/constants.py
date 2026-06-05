LANE_COUNT = 176

SUPPORTED_PACKAGES = ("LQFP64", "LQFP100")

PACKAGE_PIN_COUNTS = {
    "LQFP48": 48,
    "LQFP64": 64,
    "LQFP100": 100,
    "LQFP144": 144,
    "LQFP176": 176,
}

CARD_IDS = {
    "LQFP64": 0x0001,
    "LQFP100": 0x0002,
    "LQFP144": 0x0003,
    "LQFP176": 0x0004,
}

CARD_ID_LABELS = {
    0x0001: "LQFP64 socket card",
    0x0002: "LQFP100 socket card",
    0x0003: "LQFP144 socket card",
    0x0004: "LQFP176 socket card",
}

GLOBAL_NETS = (
    "GND",
    "P5V_PARENT",
    "P3V3_PARENT",
    "SVBUS",
    "VTARGET",
    "VTARGET_PRE",
    "VDDA_TGT",
    "VREF_TGT",
    "VBAT_TGT",
    "TARGET_PWR_EN",
    "TARGET_FAULT_N",
)

SERVICE_NETS = (
    "SWDIO_TGT",
    "SWCLK_TGT",
    "SWO_TGT",
    "NRST_TGT",
    "BOOT0_TGT",
    "UART_TX_TGT",
    "UART_RX_TGT",
    "USB_DP_TGT",
    "USB_DM_TGT",
)

HYPERBUS_NETS = (
    "OCTOSPI_CLK",
    "OCTOSPI_NCS0",
    "OCTOSPI_NCS1",
    "OCTOSPI_DQS",
    "OCTOSPI_IO0",
    "OCTOSPI_IO1",
    "OCTOSPI_IO2",
    "OCTOSPI_IO3",
    "OCTOSPI_IO4",
    "OCTOSPI_IO5",
    "OCTOSPI_IO6",
    "OCTOSPI_IO7",
    "MCP_RESET_N",
    "MCP_INT_N",
    "MCP_P3V",
)


def lane_name(index: int) -> str:
    if index < 1 or index > LANE_COUNT:
        raise ValueError(f"Lane index must be 1..{LANE_COUNT}, got {index}")
    return f"CARD_LANE_{index:03d}"


def package_raw_pin_name(package_name: str, physical_pin_number: int) -> str:
    package_digits = "".join(ch for ch in package_name if ch.isdigit())
    return f"PKG{package_digits}_PIN_{physical_pin_number:03d}_RAW"


def lane_bank(index: int) -> str:
    if 1 <= index <= 32:
        return "A"
    if 33 <= index <= 64:
        return "B"
    if 65 <= index <= 100:
        return "C"
    if 101 <= index <= 144:
        return "D"
    if 145 <= index <= 176:
        return "E"
    return "INVALID"


def normalize_package_name(value: str | None, pin_count: int | None = None) -> str | None:
    if value:
        text = value.upper().replace(" ", "").replace("-", "")
        for package_name in PACKAGE_PIN_COUNTS:
            if package_name in text:
                return package_name
        if text.startswith("LQFP"):
            suffix = "".join(ch for ch in text if ch.isdigit())
            if suffix:
                return f"LQFP{suffix}"
    if pin_count in (48, 64, 100, 144, 176):
        return f"LQFP{pin_count}"
    return value
