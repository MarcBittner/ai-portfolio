"""The made-up standard hall, revision 7, and the three cabinets. Data only."""

AS_OF = "January 4, 2027"
CABINETS_IN_HALL = 48
ROWS, PER_ROW = 6, 8
UNITS = "ABCD"
# Each row hangs on two of the four power units; the six rows use the six different pairs.
ROW_PAIRS = ("AB", "CD", "AC", "BD", "AD", "BC")

VOLTS, POWER_FACTOR, AMP_LIMIT = 415, 0.95, 0.80
GENERATOR_LIMIT = 0.90
UPS_EFFICIENCY = 0.96
OUTSIDE_COOLERS = 0.05  # share of the cabinets' power
PUMP_SHARE, FAN_SHARE = 0.02, 0.04  # share of the installed size
TRANSFORMER_PF = 0.95
LITRES_PER_KW_MIN, WATER_SPEED = 1.5, 3.0  # l/min for each kW, m/s
BORE_MM = {3: 76.2, 4: 101.6, 6: 152.4}
APPROACH_C = 8  # water without a chiller is this much warmer than the hottest outdoor air

# key, name, what it is, unit of size, sizes, revision 7, how many installed, how many must do the work
TYPES = (
    ("tap", "Tap box", "the plug from the busway to the cabinet", "A",
     (63, 125, 160, 200, 250, 320), 125, 96, None),
    ("busway", "Busway", "the power rail over a row", "A",
     (800, 1000, 1250, 1600, 2000, 2500), 1250, 12, None),
    ("ups", "Power unit", "battery-backed supply of the cabinets", "kW",
     (1000, 1250, 1600, 2000, 2500), 1250, 4, 3),
    ("generator", "Generator", "engine that takes over when the grid fails", "kW",
     (1500, 1800, 2000, 2500, 3000), 1800, 5, 4),
    ("transformer", "Transformer", "steps the grid voltage down", "kVA",
     (2500, 3150, 4000, 5000), 2500, 3, 2),
    ("cdu", "Water cooling unit", "pumps cooled water to the cabinets", "kW",
     (800, 1000, 1200, 1600, 2300), 1000, 5, 4),
    ("pipe", "Row pipe", "carries the water along a row", "inch",
     (3, 4, 6), 3, 6, None),
    ("air", "Air cooler", "takes the heat that stays in the air", "kW",
     (150, 200, 300, 400), 200, 6, 5),
    ("floor", "Floor", "weight one cabinet place may carry", "kg",
     (1500, 2000, 2500, 3700), 1500, 48, None),
)
KEYS = tuple(t[0] for t in TYPES)
SIZES = {t[0]: t[4] for t in TYPES}
REV7 = {t[0]: t[5] for t in TYPES}
COUNT = {t[0]: t[6] for t in TYPES}


def cabinet(kw, water_share, max_water_c, kg):
    return {"kw": kw, "water_share": water_share, "max_water_c": max_water_c, "kg": kg}


CABINETS = {
    "A": cabinet(90, 0.85, 32, 1400),
    "B": cabinet(120, 0.90, 40, 1700),
    "C": cabinet(120, 0.68, 32, 1400),
}
TODAY = cabinet(60, 0.80, 32, 1300)
