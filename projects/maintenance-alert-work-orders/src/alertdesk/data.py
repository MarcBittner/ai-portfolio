"""Invented plant data. Every series and past work order comes from a seeded generator."""
import random

HOURS = 21 * 24
BASELINE_HOURS = 14 * 24
MODES = ["normal", "bearing_wear", "misalignment", "lubrication_loss", "overload"]
LABELS = {"normal": "No fault", "bearing_wear": "Bearing wear", "misalignment": "Shaft misalignment",
          "lubrication_loss": "Loss of lubrication", "overload": "Motor overload"}
# Full-severity change per mode: vibration (fraction), temperature (deg C), current (fraction).
EFFECT = {"normal": (0, 0, 0), "bearing_wear": (0.9, 9, 0.02), "misalignment": (0.7, 2, 0.14),
          "lubrication_loss": (0.25, 17, 0.03), "overload": (0.08, 11, 0.32)}

# id, name, kind, area, healthy vibration mm/s, temperature C, current A, injected fault, severity
ASSETS = [
    ("P-104", "Coolant pump 4", "pump", "Machining", 2.1, 52, 14, "bearing_wear", 0.8),
    ("C-201", "Air compressor 1", "compressor", "Utilities", 6.6, 76, 38, "normal", 0),
    ("M-310", "Conveyor drive 10", "conveyor", "Packaging", 2.8, 55, 11, "misalignment", 0.75),
    ("F-022", "Exhaust fan 22", "fan", "Paint line", 3.0, 48, 9, "lubrication_loss", 0.8),
    ("P-117", "Transfer pump 17", "pump", "Tank farm", 3.4, 58, 22, "overload", 0.7),
    ("F-031", "Supply fan 31", "fan", "Assembly", 2.4, 45, 8, "normal", 0),
    ("M-322", "Conveyor drive 22", "conveyor", "Shipping", 4.9, 66, 17, "normal", 0),
    ("C-205", "Chiller compressor 5", "compressor", "Utilities", 3.8, 63, 41, "bearing_wear", 0.45),
]

FIXES = {
    "bearing_wear": ("replace bearing", "Grinding noise at drive end, vibration climbing and housing warm. Bearing race pitted.",
                     ["Lock out and tag out", "Check drive-end bearing play", "Replace bearing and seal", "Run and record vibration"],
                     ["drive-end bearing", "shaft seal"], 4.0),
    "misalignment": ("realign shaft", "Vibration up and motor drawing more current after the last refit. Coupling insert chewed.",
                     ["Lock out and tag out", "Check soft foot", "Laser align the shaft coupling", "Replace coupling insert"],
                     ["coupling insert", "shim pack"], 3.0),
    "lubrication_loss": ("restore lubrication", "Running hot with slight chatter. Grease dry and dark, fitting blocked.",
                         ["Lock out and tag out", "Clear the grease fitting", "Regrease to the plate quantity", "Recheck temperature after one hour"],
                         ["grease cartridge", "grease fitting"], 1.5),
    "overload": ("clear overload", "Amps high and motor hot, thermal overload tripped. Found material binding the driven end.",
                 ["Lock out and tag out", "Clear the obstruction or check discharge valve", "Meter each phase", "Reset overload and monitor amps"],
                 ["overload relay"], 2.0),
}
SHORTHAND = {
    "bearing_wear": "brg noisy, vib high, changed brg",
    "misalignment": "cplg worn, alignment out, amps up slightly",
    "lubrication_loss": "temp high, no lube, regreased",
    "overload": "tripped OL, hi amps, jammed",
}
UNRELATED = [
    ("inspect guards", "Quarterly guard and label inspection. Vibration and temperature normal, no action.", ["Inspect guards"], []),
    ("replace drive belt", "Belt cracked and slipping, squeal on start.", ["Lock out and tag out", "Replace belt"], ["drive belt"]),
    ("repair seal leak", "Fluid on the floor under the gland.", ["Lock out and tag out", "Replace seal"], ["shaft seal"]),
]
KINDS = ["pump", "compressor", "conveyor", "fan"]


def history() -> list[tuple]:
    rows, n = [], 4100
    for kind in KINDS:
        for mode, (title, notes, steps, parts, hours) in FIXES.items():
            for text, extra in ((notes, 0.0), (SHORTHAND[mode], 0.5)):
                n += 7
                rows.append((f"WO-{n}", kind, mode, f"{kind.title()}: {title}", text, steps, parts, hours + extra))
        for title, notes, steps, parts in UNRELATED:
            n += 7
            rows.append((f"WO-{n}", kind, "normal", f"{kind.title()}: {title}", notes, steps, parts, 1.0))
    return rows


def series(rng: random.Random, base: tuple, mode: str, severity: float, benign: str = "",
           spread: tuple = (1, 1, 1)) -> list[tuple]:
    vib, temp, cur = base
    dv, dt, dc = (effect * s for effect, s in zip(EFFECT[mode], spread))
    out = []
    for hour in range(HOURS):
        ramp = max(0.0, min(1.0, (hour - (HOURS - 96)) / 60)) * severity
        step = 1.0 if benign == "load" and hour >= HOURS - 48 else 0.0
        out.append((
            round(vib * (1 + dv * ramp) * (1 + rng.gauss(0, 0.05)), 3),
            round(temp + dt * ramp + 2.5 * step + rng.gauss(0, 1.1), 2),
            round(cur * (1 + dc * ramp + 0.07 * step) * (1 + rng.gauss(0, 0.025)), 3),
        ))
    return out


def cases(seed: int, n: int) -> list[tuple[str, list[tuple], str]]:
    """Labelled machines the models have not seen. About a third are healthy, some with a harmless load rise."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        mode = "normal" if i % 3 == 0 else MODES[1 + i % 4]
        base = (rng.uniform(1.8, 6.8), rng.uniform(44, 76), rng.uniform(8, 42))
        severity = 0 if mode == "normal" else rng.uniform(0.3, 1.0)
        benign = "load" if mode == "normal" and rng.random() < 0.4 else ""
        spread = tuple(rng.uniform(0.4, 1.6) for _ in range(3))
        out.append((rng.choice(KINDS), series(rng, base, mode, severity, benign, spread), mode))
    return out
