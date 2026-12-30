"""A machine stops in the middle of a run: start over, or go on from the last checkpoint."""

from math import sqrt

TOTAL_STEPS = 12_000
STEP_S = 0.5
RESTART_S = 180  # get a new machine and start the program
LOAD_S = 40  # read the checkpoint back
INTERVALS = (0, 250, 500, 1000, 2000, 4000)  # 0: never save


def one(stop_at: int, every: int, save_s: float) -> dict:
    """Run time when the machine stops after `stop_at` finished steps and saves happen every `every` steps."""
    last = stop_at // every * every if every else 0
    lost = stop_at - last
    # A save after the very last step is the finished model, which every plan writes, so it is not counted.
    saves = (TOTAL_STEPS - 1) // every if every else 0
    saving = saves * save_s
    redo = lost * STEP_S
    load = LOAD_S if last else 0
    return {"every": every, "from_step": last, "lost_steps": lost, "saves": saves, "saving_s": saving,
            "redo_s": redo, "restart_s": RESTART_S + load,
            "total_s": TOTAL_STEPS * STEP_S + saving + redo + RESTART_S + load}


def best_rule(save_s: float, stops_per_day: float) -> int:
    """Steps between saves that costs least on average (Young's rule: sqrt(2 x save time x time between stops))."""
    return round(sqrt(2 * save_s * 86_400 / stops_per_day) / STEP_S)


def study(stop_at: int, every: int, save_s: float = 30, stops_per_day: float = 2) -> dict:
    chosen = one(stop_at, every, save_s)
    scratch = one(stop_at, 0, save_s)
    return {"clean_run_s": TOTAL_STEPS * STEP_S, "total_steps": TOTAL_STEPS, "stop_at": stop_at,
            "save_s": save_s, "chosen": chosen, "start_over": scratch,
            "gained_s": scratch["total_s"] - chosen["total_s"],
            "table": [one(stop_at, k, save_s) for k in INTERVALS],
            "stops_per_day": stops_per_day, "rule_steps": best_rule(save_s, stops_per_day)}
