"""Synthetic emission-factor table. Values are illustrative, not for reporting."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Factor:
    id: str
    name: str
    category: str
    kg_co2e_per_kg: float
    aliases: dict[str, float]
    mass_range_g: tuple[float, float]
    default_mass_g: float


def _f(id, name, cat, val, aliases, rng, default):
    return Factor(id, name, cat, val, aliases, rng, default)


FACTORS: list[Factor] = [
    _f("IC-MCU", "Microcontroller / SoC IC", "semiconductor", 1650,
       {"mcu": 3, "microcontroller": 3, "soc": 3, "cortex": 2, "stm32": 3, "esp32": 3, "nrf52": 3,
        "arm": 1, "lqfp": 1, "qfn": 1, "processor": 2}, (0.05, 8), 0.4),
    _f("IC-MEM", "Memory IC (DRAM / flash)", "semiconductor", 1900,
       {"flash": 3, "dram": 3, "ddr3": 3, "ddr4": 3, "eeprom": 3, "memory": 2, "nand": 3,
        "sdram": 3, "spi": 1, "winbond": 1, "mb": 1, "gb": 1}, (0.05, 3), 0.3),
    _f("IC-PWR", "Power-management IC", "semiconductor", 1200,
       {"pmic": 3, "ldo": 3, "buck": 3, "regulator": 3, "dcdc": 3, "converter": 2, "charger": 2,
        "boost": 2, "power": 1, "mosfet": 2}, (0.05, 5), 0.3),
    _f("CAP-MLCC", "Ceramic capacitor (MLCC)", "passive", 95,
       {"mlcc": 3, "ceramic": 3, "x7r": 3, "x5r": 3, "c0g": 3, "np0": 3, "cap": 1, "capacitor": 1,
        "0402": 1, "0603": 1, "nf": 1, "pf": 1, "100nf": 1}, (0.0005, 0.1), 0.004),
    _f("CAP-ELEC", "Aluminium electrolytic capacitor", "passive", 18,
       {"electrolytic": 3, "elko": 3, "alu": 1, "polymer": 2, "radial": 2, "low-esr": 2,
        "cap": 1, "capacitor": 1, "uf": 1, "470uf": 1}, (0.2, 8), 1.2),
    _f("RES-CHIP", "Chip resistor", "passive", 60,
       {"resistor": 3, "res": 2, "ohm": 2, "kohm": 2, "1%": 1, "thick": 1, "film": 1, "0402": 1,
        "0603": 1, "10k": 1, "4k7": 1}, (0.0004, 0.05), 0.002),
    _f("IND", "Inductor / ferrite bead", "passive", 22,
       {"inductor": 3, "ferrite": 3, "bead": 3, "choke": 3, "uh": 2, "nh": 2, "coil": 1,
        "shielded": 1}, (0.01, 6), 0.3),
    _f("LED", "LED", "passive", 210,
       {"led": 3, "diode": 1, "rgb": 2, "indicator": 1, "smd": 0.5, "lamp": 1}, (0.005, 1), 0.05),
    _f("XTAL", "Crystal / oscillator", "passive", 120,
       {"crystal": 3, "xtal": 3, "oscillator": 3, "mhz": 2, "khz": 2, "tcxo": 3, "resonator": 2},
       (0.02, 1), 0.08),
    _f("SENSOR", "MEMS sensor / microphone", "semiconductor", 400,
       {"mems": 3, "sensor": 3, "microphone": 3, "mic": 3, "accelerometer": 3, "imu": 3,
        "humidity": 2, "temperature": 2, "gyro": 3, "pressure": 2, "ntc": 2}, (0.02, 2), 0.1),
    _f("PCB", "Printed circuit board, FR-4", "board", 140,
       {"pcb": 3, "board": 2, "fr4": 3, "fr-4": 3, "layer": 2, "laminate": 2, "bare": 1,
        "enig": 1, "hasl": 1, "substrate": 2}, (3, 120), 14),
    _f("CONN", "Connector / header / USB", "connector", 28,
       {"connector": 3, "header": 3, "usb": 3, "jst": 3, "socket": 2, "receptacle": 2,
        "pin": 1, "usb-c": 3, "terminal": 2, "rj45": 3, "jack": 2}, (0.1, 25), 1.5),
    _f("FFC", "Flex cable (FFC / FPC)", "connector", 85,
       {"ffc": 3, "fpc": 3, "flex": 3, "flexible": 2, "ribbon": 2, "polyimide": 2, "zif": 1},
       (0.1, 6), 0.6),
    _f("CASE-ABS", "ABS plastic enclosure", "enclosure", 3.8,
       {"abs": 3, "plastic": 2, "enclosure": 1, "housing": 1, "case": 1, "injection": 1,
        "molded": 1, "moulded": 1, "cover": 1, "bezel": 1}, (5, 600), 80),
    _f("CASE-PC", "Polycarbonate enclosure", "enclosure", 7.6,
       {"polycarbonate": 3, "pc": 2, "pc/abs": 2, "lens": 1, "diffuser": 1, "transparent": 1,
        "enclosure": 1, "housing": 1, "case": 1, "cover": 1}, (3, 400), 40),
    _f("CASE-AL", "Aluminium enclosure, primary", "enclosure", 16.5,
       {"aluminium": 3, "aluminum": 3, "al6061": 3, "extruded": 2, "cnc": 2, "anodized": 2,
        "heatsink": 2, "enclosure": 1, "housing": 1, "case": 1, "alu": 1, "al": 1}, (10, 800), 120),
    _f("CASE-AL-REC", "Aluminium enclosure, recycled", "enclosure", 4.2,
       {"recycled": 3, "secondary": 2, "post-consumer": 3, "pcr": 3, "aluminium": 1, "aluminum": 1,
        "enclosure": 1, "housing": 1, "al": 1}, (10, 800), 120),
    _f("BATT", "Li-polymer cell", "battery", 12,
       {"battery": 3, "lipo": 3, "li-po": 3, "li-ion": 3, "cell": 2, "mah": 3, "lithium": 3,
        "18650": 3, "pack": 1}, (5, 400), 45),
    _f("DISPLAY", "LCD module", "display", 95,
       {"lcd": 3, "display": 3, "tft": 3, "oled": 2, "panel": 2, "touchscreen": 2, "glass": 1,
        "inch": 1, "module": 1}, (10, 400), 60),
    _f("CABLE", "Copper cable, PVC jacket", "cable", 6.5,
       {"cable": 3, "wire": 3, "harness": 3, "pvc": 2, "awg": 3, "copper": 2, "lead": 1,
        "cord": 2}, (2, 300), 25),
    _f("PACK", "Cardboard packaging", "packaging", 1.1,
       {"carton": 3, "cardboard": 3, "box": 2, "packaging": 3, "corrugated": 3, "paper": 2,
        "insert": 1, "sleeve": 2, "manual": 1}, (10, 800), 90),
    _f("FASTENER", "Steel fasteners", "mechanical", 2.4,
       {"screw": 3, "bolt": 3, "nut": 2, "washer": 2, "fastener": 3, "m2": 2, "m3": 2, "steel": 2,
        "stainless": 2, "standoff": 2}, (0.05, 20), 0.6),
    _f("SOLDER", "Solder SAC305", "mechanical", 18,
       {"solder": 3, "sac305": 3, "paste": 2, "flux": 1, "tin": 1, "sn96.5": 3, "wire": 0.5},
       (0.1, 30), 1),
    _f("TIM", "Thermal interface pad", "mechanical", 5.5,
       {"thermal": 3, "pad": 2, "silicone": 3, "gap": 2, "tim": 3, "interface": 2, "putty": 2,
        "w/mk": 3}, (0.1, 30), 2),
]

BY_ID = {f.id: f for f in FACTORS}
