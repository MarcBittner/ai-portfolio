"""The three returned servers. Every name, serial and line of customer data is made up."""

import random
import re
from pathlib import Path

BLOCK = 4096
BLOCKS = 512
SIZE = BLOCK * BLOCKS
WORN_BLOCKS = [64, 65, 66, 67, 68, 69, 300, 301]
LINE = re.compile(rb"[ -~]{20,}(?=\n)")

# Per file: name, first block, blocks, the text of one line.
SERVERS = {
    "s1": {
        "name": "Server 1",
        "customer": "an accounting office",
        "worn": None,
        "disks": [
            [("invoices.csv", 20, 30, "invoice INV-{n:05d} | client K-{k:03d} | amount {a} | unpaid")],
            [("payroll.csv", 90, 40, "payroll employee E-{k:03d} | month 2026-{m:02d} | net pay {a}")],
        ],
    },
    "s2": {
        "name": "Server 2",
        "customer": "a medical clinic",
        "worn": 2,
        "disks": [
            [("billing.csv", 16, 24, "billing patient P-{k:04d} | visit 2026-{m:02d} | charge {a}")],
            [
                ("appointments.csv", 40, 40, "appointment patient P-{k:04d} | 2026-{m:02d}-14 09:15 | follow-up"),
                ("lab-results.csv", 150, 20, "lab result patient P-{k:04d} | sample {n:05d} | value {a}"),
                ("referrals.csv", 290, 30, "referral patient P-{k:04d} | to specialist {m} | ref {n:05d}"),
            ],
        ],
    },
    "s3": {
        "name": "Server 3",
        "customer": "a game studio",
        "worn": None,
        "disks": [
            [("players.csv", 8, 40, "player account G-{n:05d} | region {m} | coins {a}")],
            [("scores.csv", 200, 60, "score player G-{n:05d} | level {m} | points {a}")],
            [("chat.log", 400, 30, "chat message {n:05d} | player G-{k:04d} | room {m}")],
        ],
    },
}


def serial(server: str, disk: int, replaced: bool) -> str:
    return f"SN-{server.upper()}-{disk}{'-NEW' if replaced else '-A7'}"


def record(server: str, replaced: bool) -> list[dict]:
    """What the server is supposed to hold, as written down when it was rented out."""
    worn = SERVERS[server]["worn"]
    return [
        {"disk": n, "serial": serial(server, n, replaced and n == worn), "bytes": SIZE}
        for n in range(1, len(SERVERS[server]["disks"]) + 1)
    ]


def image(folder: Path, disk: int) -> Path:
    return folder / f"disk{disk}.img"


def label(folder: Path, disk: int) -> Path:
    return folder / f"disk{disk}.label"


def make(folder: Path, server: str, replaced: bool) -> None:
    """The server as the customer gave it back. A replaced disk is new and empty."""
    folder.mkdir(parents=True, exist_ok=True)
    rand = random.Random(server)
    for number, files in enumerate(SERVERS[server]["disks"], 1):
        new = replaced and number == SERVERS[server]["worn"]
        with image(folder, number).open("wb") as out:
            out.truncate(SIZE)
            out.write(bytes(SIZE))
            for name, first, blocks, text in [] if new else files:
                for block in range(first, first + blocks):
                    lines = b"".join(
                        f"{name} | {text}\n".format(
                            n=block * 100 + i, k=rand.randrange(1, 900), m=rand.randrange(1, 13),
                            a=rand.randrange(20, 9000),
                        ).encode()
                        for i in range(20)
                    )
                    out.seek(block * BLOCK)
                    out.write(lines[:BLOCK])
        label(folder, number).write_text(serial(server, number, new) + "\n")


def scan(path: Path) -> tuple[list[int], list[str]]:
    """Read every block, as the next customer could. Returns blocks that are not empty, and their lines."""
    used, lines = [], []
    with path.open("rb") as disk:
        number = 0
        while block := disk.read(BLOCK):
            if block.count(0) != len(block):
                used.append(number)
                lines += [m.decode("ascii") for m in LINE.findall(block)]
            number += 1
    return used, lines
