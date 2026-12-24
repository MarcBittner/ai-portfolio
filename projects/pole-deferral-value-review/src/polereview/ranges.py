"""How far each input that nobody measured may be from the truth."""
from math import pi

from . import rules
from .strength import Ranges

DEFAULTS = {
    "circ_loss_pct_year": 0.25, "circ_over_pct": 5, "shell_assumed_min_in": 2.0, "shell_drawing_pct": 25,
    "span_drawing_pct": 5, "span_assumed_pct": 15, "angle_drawing_deg": 0.5, "angle_assumed_deg": 2,
    "tension_drawing_pct": 10, "tension_assumed_pct": 25, "cable_drawing_pct": 15, "cable_assumed_pct": 40,
}
MOST_LOSS = 0.4

FIELDS = {"circ": "groundline_circumference", "shell": "remaining_shell", "span": "span", "angle": "line_angle",
          "tension": "conductor_tension", "cable": "cable_diameter"}
COLUMNS = {"circ": "groundline_circumference_in", "shell": "remaining_shell_in", "angle": "line_angle_deg",
           "tension": "conductor_tension_lb", "cable": "cable_diameter_in"}


def source(row: dict, name: str) -> str:
    if name in ("circ", "shell") and not row[COLUMNS[name]]:
        return "assumed"
    return row[FIELDS[name] + "_source"]


def of(row: dict, a: dict, this_year: int) -> Ranges:
    def percent(name: str, value: float) -> tuple[float, float]:
        kind = source(row, name)
        share = 0 if kind == "measured" else a[f"{name}_{kind}_pct"] / 100
        return value * (1 - share), value * (1 + share)

    circ = row["groundline_circumference_in"]
    if source(row, "circ") == "measured":
        around = (circ, circ)
    else:
        if source(row, "circ") == "assumed":
            circ = rules.new_circumference(row["species"], row["length_ft"], row["pole_class"])
        age = max(0, this_year - row["year_set"])
        around = (circ * (1 - min(MOST_LOSS, a["circ_loss_pct_year"] / 100 * age)), circ * (1 + a["circ_over_pct"] / 100))

    solid = around[1] / (2 * pi)
    if source(row, "shell") == "assumed":
        shell = (min(a["shell_assumed_min_in"], solid), solid)
    else:
        shell = tuple(min(v, solid) for v in percent("shell", row["remaining_shell_in"]))

    angle = row["line_angle_deg"]
    slack = 0 if source(row, "angle") == "measured" else a[f"angle_{source(row, 'angle')}_deg"]
    return {"circ": around, "shell": shell, "span": percent("span", (row["span_back_ft"] + row["span_ahead_ft"]) / 2),
            "angle": (max(0, angle - slack), angle + slack),
            "tension": percent("tension", row["conductor_tension_lb"]),
            "cable": percent("cable", row["cable_diameter_in"])}
