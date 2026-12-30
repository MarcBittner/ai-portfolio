"""Invented contributors. Measurements only: there are no photos and no people behind them."""
from __future__ import annotations

from datetime import date, timedelta


def photo(n: int, category: str, taken: date | None, angle: str | None = None, **over) -> dict:
    hash_ = f"{(n * 0x9E3779B97F4A7C15) % (1 << 64):016x}"
    return {"name": f"{category}-{n:02d}.jpg", "category": category, "taken_on": taken, "width": 1440, "height": 1920,
            "brightness": 128.0, "sharpness": 240.0, "hash": hash_, "angle": angle, **over}


def samples(today: date) -> list[dict]:
    ago = lambda days: today - timedelta(days=days)  # noqa: E731
    good = [photo(1, "recent", today), photo(2, "recent", today), photo(3, "pose", today, "left"), photo(4, "pose", today, "up"),
            photo(5, "history", ago(200)), photo(6, "history", ago(900)), photo(7, "history", ago(1700)), photo(8, "history", ago(2500))]
    poor = [photo(11, "recent", today), photo(12, "recent", today, brightness=28.0), photo(13, "recent", today, sharpness=18.0),
            photo(14, "pose", today, "left"), photo(15, "pose", today, "left"), photo(16, "history", ago(400)),
            photo(17, "history", ago(4200)), photo(18, "history", None, width=480, height=640)]
    close = [photo(21, "recent", today), photo(22, "recent", today), photo(23, "pose", today, "right"), photo(24, "pose", today, "down"),
             photo(25, "history", ago(30)), photo(26, "history", ago(60)), photo(27, "history", ago(90))]
    close.append({**close[0], "name": "recent-again.jpg"})
    return [{"id": "complete", "who": "Sample A", "note": "A full set", "photos": good},
            {"id": "poor", "who": "Sample B", "note": "Dark, blurred and undated photos", "photos": poor},
            {"id": "one-season", "who": "Sample C", "note": "Older selfies all from one season", "photos": close}]
