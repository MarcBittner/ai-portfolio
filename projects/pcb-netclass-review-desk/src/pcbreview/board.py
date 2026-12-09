"""An invented sensor board. Units are millimetres."""
from __future__ import annotations

import copy

SIZE = (60, 44)

CLASSES = {
    "usb_diff": {"label": "USB differential pair", "width": 0.20, "clearance": 0.15, "max_vias": 2, "skew": 0.50},
    "power_3a": {"label": "Power, 3 A", "width": 1.00, "clearance": 0.30, "max_vias": 4},
    "signal": {"label": "Low-speed signal", "width": 0.15, "clearance": 0.15, "max_vias": 4},
    "high_voltage": {"label": "High voltage, 48 V", "width": 0.50, "clearance": 1.20, "max_vias": 2},
}


def _t(net: str, width: float, *points: tuple[float, float], layer: str = "top") -> dict:
    return {"net": net, "layer": layer, "width": width, "points": [list(p) for p in points]}


_BOARD = {
    "name": "sensor-hub rev B",
    "nets": {
        "VBUS_5V": {"class": "power_3a"},
        "USB_DP": {"class": "usb_diff", "pair": "USB_DN"},
        "USB_DN": {"class": "usb_diff", "pair": "USB_DP"},
        "I2C_SCL": {"class": "signal"},
        "I2C_SDA": {"class": "signal"},
        "3V3_RAIL": {"class": "power_3a"},
        "LED_A": {"class": "signal"},
        "LED_B": {"class": "signal"},
        "MOTOR_PWM": {"class": "signal"},
        "VIN_48V": {"class": None},
        "TEMP_SENSE": {"class": "signal"},
    },
    "traces": [
        _t("VBUS_5V", 0.40, (4, 4), (56, 4)),
        _t("USB_DP", 0.20, (4, 9), (14, 9), (18, 11), (56, 11)),
        _t("USB_DN", 0.20, (4, 9.6), (13.7, 9.6), (17.7, 11.6), (53, 11.6)),
        _t("I2C_SCL", 0.15, (4, 17), (56, 17)),
        _t("I2C_SDA", 0.15, (4, 19), (16, 19), (18, 17.22), (40, 17.22), (42, 19), (56, 19)),
        _t("LED_A", 0.15, (4, 23.45), (56, 23.45)),
        _t("3V3_RAIL", 0.40, (4, 24.2), (56, 24.2)),
        _t("LED_B", 0.15, (4, 24.95), (56, 24.95)),
        _t("MOTOR_PWM", 0.15, (4, 29), (20, 29)),
        _t("MOTOR_PWM", 0.15, (20, 29), (44, 29), layer="bottom"),
        _t("MOTOR_PWM", 0.15, (44, 29), (56, 29)),
        _t("VIN_48V", 0.60, (4, 35), (56, 35)),
        _t("TEMP_SENSE", 0.15, (4, 38), (18, 38), (20, 36.1), (38, 36.1), (40, 38), (56, 38)),
    ],
    "vias": [{"net": "MOTOR_PWM", "x": x, "y": 29} for x in (20, 26, 32, 38, 44)],
}


def sample() -> dict:
    return copy.deepcopy(_BOARD)
