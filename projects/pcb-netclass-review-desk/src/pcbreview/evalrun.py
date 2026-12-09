"""Eval: plant one known fault in an otherwise clean generated board, then see if the checker and fixer handle it."""
from __future__ import annotations

import random

from .assist import by_name
from .fixes import propose
from .rules import check

KINDS = ("width", "clearance", "skew", "vias")

LABELLED_NETS = {
    "USB_DP": "usb_diff", "USB_DN": "usb_diff", "VBUS": "power_3a", "VCC_CORE": "power_3a", "12V_FAN": "power_3a",
    "VIN_48V": "high_voltage", "HV_BUS": "high_voltage", "24V_IN": "high_voltage", "SPI_CLK": "signal",
    "UART_TX": "signal", "RESET_N": "signal", "MOTOR_SUPPLY": "power_3a", "BATT": "power_3a",
}


def clean_board(rng: random.Random) -> dict:
    y = rng.uniform(3, 5)
    x1 = rng.uniform(44, 56)

    def run(net, width, y):
        return {"net": net, "layer": "top", "width": width,
                "points": [[4, y], [10, y], [12, y], [x1 - 8, y], [x1 - 6, y], [x1, y]]}

    return {
        "nets": {"PWR": {"class": "power_3a"}, "A_P": {"class": "usb_diff", "pair": "A_N"},
                 "A_N": {"class": "usb_diff", "pair": "A_P"}, "S1": {"class": "signal"}, "S2": {"class": "signal"}},
        "traces": [run("PWR", 1.0, y), run("A_P", 0.2, y + 6), run("A_N", 0.2, y + 9),
                   run("S1", 0.15, y + 15), run("S2", 0.15, y + 18)],
        "vias": [],
    }


def plant(board: dict, kind: str, rng: random.Random) -> str:
    t = {x["net"]: x for x in board["traces"]}
    if kind == "width":
        t["PWR"]["width"] = round(rng.uniform(0.2, 0.9), 2)
        return "width:PWR"
    if kind == "clearance":
        y = t["S1"]["points"][0][1] + 0.15 + rng.uniform(0.02, 0.12)
        for p in t["S2"]["points"][2:4]:
            p[1] = y
        return "clearance:S1+S2"
    if kind == "skew":
        t["A_N"]["points"][-1][0] -= rng.uniform(0.8, 4)
        return "skew:A_N+A_P"
    board["vias"] = [{"net": "S1", "x": 10 + i * 4, "y": t["S1"]["points"][0][1]} for i in range(rng.randint(5, 8))]
    return "vias:S1"


def run(per_kind: int = 25, seed: int = 7) -> dict:
    rng = random.Random(seed)
    rows = []
    false_alarms = sum(bool(check(clean_board(rng))) for _ in range(per_kind))
    for kind in KINDS:
        caught = exact = fixed = 0
        for _ in range(per_kind):
            board = clean_board(rng)
            want = plant(board, kind, rng)
            found = check(board)
            hit = next((v for v in found if v["id"] == want), None)
            caught += hit is not None
            exact += [v["id"] for v in found] == [want]
            fixed += bool(hit) and propose(board, hit, found)["ok"]
        rows.append({"rule": kind, "planted": per_kind, "caught": caught, "no_extra_flags": exact, "auto_fixed": fixed})
    names = sum(by_name(n) == c for n, c in LABELLED_NETS.items())
    gate = false_alarms == 0 and all(r["caught"] == r["planted"] == r["no_extra_flags"] for r in rows)
    return {"rules": rows, "clean_boards": per_kind, "false_alarms": false_alarms,
            "name_rules": {"right": names, "of": len(LABELLED_NETS)}, "gate": "pass" if gate else "fail"}


if __name__ == "__main__":
    import json
    import sys

    result = run()
    print(json.dumps(result, indent=2))
    sys.exit(result["gate"] != "pass")
