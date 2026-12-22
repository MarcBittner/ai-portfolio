"""Invented yard and appointment extracts, deterministic, with the faults a real extract tends to carry."""
import random

LETTER_VALUES = [10, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 34, 35, 36, 37, 38]
TRUCKERS = ["Harbor Drayage", "Blue Crane Transport", "Seaside Haulage", "Pier Nine Logistics"]


def check_digit(stem: str) -> int:
    values = [int(c) if c.isdigit() else LETTER_VALUES[ord(c) - 65] for c in stem]
    return sum(v << i for i, v in enumerate(values)) % 11 % 10


def extracts(seed: int = 7):
    rng = random.Random(seed)
    stacks = {(bay, row): [] for bay in range(1, 9) for row in range(1, 5)}
    numbers = []
    while len(numbers) < 72:
        stem = rng.choice(["DMOU", "KLPU", "VXTU", "QRSU"]) + f"{rng.randrange(10**6):06d}"
        key = rng.choice([k for k, s in stacks.items() if len(s) < 4])
        number = stem + str(check_digit(stem))
        stacks[key].append(number)
        numbers.append(number)

    yard = []
    for (bay, row), stack in stacks.items():
        for tier, number in enumerate(stack, 1):
            position = rng.choice(["B{:02d}-{}-{}", "b{:02d}.{}.{}", "B {:02d} {} {}"]).format(bay, row, tier)
            yard.append((number, position))

    buried = [n for s in stacks.values() for n in s[:-1]]
    rng.shuffle(buried)
    targets = buried[:11] + [s[-1] for s in stacks.values() if s][:4]
    appointments = []
    for i, number in enumerate(rng.sample(targets, len(targets))):
        hour, minute = 6 + i // 3, (i % 3) * 20
        stamp = [f"2026-12-22 {hour:02d}:{minute:02d}", f"12/22/2026 {hour:02d}:{minute:02d}",
                 f"22-DEC-26 {hour:02d}{minute:02d}"][i % 3]
        text = number if i % 4 else f"{number[:4].lower()} {number[4:10]}-{number[10]}"
        appointments.append((text, stamp, rng.choice(TRUCKERS)))

    typo = numbers[0][:10] + str((int(numbers[0][10]) + 1) % 10)
    appointments += [
        (appointments[0][0], "2026-12-22 11:40", appointments[0][2]),
        (typo, "2026-12-22 07:10", "Seaside Haulage"),
        ("DMOU999999" + str(check_digit("DMOU999999")), "2026-12-22 08:00", "Harbor Drayage"),
        (numbers[1], "tomorrow AM", "Pier Nine Logistics"),
    ]
    free = next(k for k, s in stacks.items() if len(s) < 4)
    ghost = "KLPU100200" + str(check_digit("KLPU100200"))
    yard += [(ghost, ""), (numbers[2][:10] + str((int(numbers[2][10]) + 3) % 10), f"B{free[0]:02d}-{free[1]}-4")]
    return yard, appointments
