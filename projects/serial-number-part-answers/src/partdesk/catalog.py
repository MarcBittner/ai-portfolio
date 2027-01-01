"""The made-up parts catalog and machine register. Built from a fixed seed, so it never changes."""

import random
from dataclasses import asdict, dataclass

MODELS = {
    "WR-40": "case wrapper",
    "PK-200": "palletizer",
    "FL-75": "rotary filler",
}
PREFIXES = {"WR-40": "WR4", "PK-200": "PK2", "FL-75": "FL7"}

PART_TYPES = [
    "drive belt", "drive chain", "sprocket", "main bearing", "seal kit", "proximity sensor",
    "drive motor", "gearbox", "air valve", "gripper pad", "suction cup", "cutting blade",
    "heater element", "control relay", "air filter", "guide rail", "return spring", "idler wheel",
    "drive coupling", "belt tensioner", "shaft encoder", "solenoid valve", "vacuum filter", "limit switch",
    "pressure gauge", "spray nozzle", "infeed roller", "drive shaft", "door latch",
    "coolant hose", "wear plate", "timing pulley",
]

# The one part whose stock record the warehouse system cannot answer, to show a real REST error.
STOCK_OUTAGE_SLOT = ("FL-75", "air filter")

REGISTERED = {
    "WR-40": [118, 299, 300, 417, 655, 902],
    "PK-200": [77, 240, 511, 512, 780, 934],
    "FL-75": [52, 363, 400, 599, 600, 845],
}
# Offered in the page's lists but absent from the register.
UNREGISTERED = {"WR-40": 1290, "PK-200": 1404, "FL-75": 1187}


@dataclass(frozen=True)
class Part:
    part_number: str
    model: str
    part_type: str
    serial_from: int
    serial_to: int | None
    replaced_by: str | None
    on_hand: int
    price_usd: float

    def public(self) -> dict:
        row = asdict(self)
        del row["on_hand"], row["price_usd"]
        row["serial_from"] = serial_text(self.model, self.serial_from)
        row["serial_to"] = None if self.serial_to is None else serial_text(self.model, self.serial_to)
        return row


def serial_text(model: str, number: int) -> str:
    return f"{PREFIXES[model]}-{number:04d}"


# Serial breaks per (model, part type); every other slot has one range for all machines.
BREAKS = {
    ("WR-40", "drive belt"): [300],
    ("WR-40", "seal kit"): [400, 800],
    ("WR-40", "drive motor"): [600],
    ("PK-200", "gripper pad"): [512],
    ("PK-200", "drive chain"): [250, 750],
    ("FL-75", "seal kit"): [600],
    ("FL-75", "heater element"): [400],
}
# How many numbers a slot has had; the last one is the current one.
CHAINS = {
    ("WR-40", "drive belt", 1): 3,
    ("WR-40", "drive belt", 0): 2,
    ("WR-40", "proximity sensor", 0): 2,
    ("WR-40", "seal kit", 1): 2,
    ("PK-200", "gripper pad", 1): 3,
    ("PK-200", "suction cup", 0): 2,
    ("PK-200", "drive chain", 2): 2,
    ("PK-200", "control relay", 0): 3,
    ("FL-75", "seal kit", 0): 3,
    ("FL-75", "air valve", 0): 2,
    ("FL-75", "cutting blade", 0): 2,
    ("FL-75", "heater element", 1): 2,
}
# Slots where the current number is at zero while an older number is still on the shelf.
OLD_STOCK_ONLY = {
    ("WR-40", "proximity sensor", 0),
    ("PK-200", "gripper pad", 1),
    ("FL-75", "air valve", 0),
    ("PK-200", "control relay", 0),
}


def build() -> dict[str, Part]:
    rng = random.Random(11)
    numbers = rng.sample(range(10000, 99999), 400)
    parts: dict[str, Part] = {}
    for model in MODELS:
        for part_type in PART_TYPES:
            edges = [1, *BREAKS.get((model, part_type), []), None]
            for slot, start in enumerate(edges[:-1]):
                end = None if edges[slot + 1] is None else edges[slot + 1] - 1
                length = CHAINS.get((model, part_type, slot))
                if length is None:
                    length = 2 if rng.random() < 0.25 else 1
                chain = [f"{PREFIXES[model][:2]}-{numbers.pop()}" for _ in range(length)]
                price = round(rng.uniform(12, 640), 2)
                for step, number in enumerate(chain):
                    current = step == length - 1
                    on_hand = rng.randint(2, 40) if current else rng.randint(0, 9)
                    if (model, part_type, slot) in OLD_STOCK_ONLY:
                        on_hand = 0 if current else rng.randint(3, 12)
                    parts[number] = Part(
                        number, model, part_type, start, end, None if current else chain[step + 1], on_hand,
                        round(price * (1 + 0.06 * step), 2),
                    )
    return parts


PARTS = build()
MACHINES = {serial_text(m, n): m for m, numbers in REGISTERED.items() for n in numbers}
