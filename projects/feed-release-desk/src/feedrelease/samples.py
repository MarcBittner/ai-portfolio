import contextlib
import random

from .contract import COLUMNS


def _rows(n: int, seed: int) -> list[list[str]]:
    rnd = random.Random(seed)
    return [
        [
            f"C{1000 + i}",
            f"M{rnd.randint(100, 399)}",
            f"P{rnd.randint(1, 6):02d}",
            f"2026-03-{rnd.randint(1, 28):02d}",
            f"{rnd.randint(2000, 180000) / 100:.2f}",
            rnd.choice(["paid", "paid", "paid", "denied", "pending"]),
        ]
        for i in range(n)
    ]


def _pack(rows: list[list[str]], header: list[str] = COLUMNS) -> str:
    return "\n".join(",".join(r) for r in [header, *rows]) + "\n"


def _totals(rows: list[list[str]]) -> tuple[int, float]:
    total = 0
    for r in rows:
        with contextlib.suppress(ValueError):
            total += round(float(r[4]) * 100)
    return len(rows), total / 100


def samples() -> dict:
    good = _rows(60, 7)
    good[11][1] = ""
    bad = _rows(60, 11)
    bad[3] = list(bad[2])
    bad[9][4] = "-45.00"
    bad[14][3] = "2026-04-19"
    bad[21][5] = "reversed?"
    bad[30][1] = ""
    bad[41][4] = "12,50".replace(",", "x")
    bad[52][3] = "2024-01-05"
    renamed = ["claim_id", "member_no", *COLUMNS[2:]]
    out = {}
    for key, label, rows, header, short in [
        ("clean", "March file", good, COLUMNS, 0),
        ("bad", "April resend", bad, COLUMNS, 0),
        ("short", "Cut-off file", good, COLUMNS, 8),
        ("renamed", "Renamed column", good, renamed, 0),
    ]:
        n, total = _totals(rows)
        out[key] = {"label": label, "csv": _pack(rows[: len(rows) - short], header), "expected_rows": n, "expected_total": total}
    return out
