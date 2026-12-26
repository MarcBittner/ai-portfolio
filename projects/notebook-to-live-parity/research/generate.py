"""Writes the invented headlines and prices: data/train_*.csv for the model, data/*.csv for the desk."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
SYMBOLS = ["KELP", "ORSA", "VANT"]
BAR = 15

GOOD = [
    "{s} listed on a second spot venue",
    "{s} audit closed with no open findings",
    "{s} bridge re-opened after upgrade",
    "{s} withdrawals un-paused after review",
    "{s} holders approve fee burn proposal",
    "{s} validators ship upgrade ahead of schedule",
    "{s} treasury adds stable reserves",
    "{s} lending cap raised by governance vote",
]
BAD = [
    "{s} de-listed by a spot venue",
    "{s} audit reports open critical findings",
    "{s} bridge paused after unusual transfers",
    "{s} withdrawals paused during review",
    "{s} holders reject fee burn proposal",
    "{s} validators delay upgrade again",
    "{s} treasury sells stable reserves",
    "{s} lending cap cut by governance vote",
]
DULL = [
    "{s} community call scheduled for Thursday",
    "{s} weekly development notes published",
    "{s} team to speak at a regional meetup",
    "{s} documentation moved to a new address",
]
# A first version that reads one way and is edited to the other within minutes.
FLIPS = [
    ("{s} venue notice: {s} listed for review", "{s} de-listed by a spot venue", -1),
    ("{s} bridge paused for upgrade", "{s} bridge re-opened after upgrade", 1),
    ("{s} withdrawals paused, team says", "{s} withdrawals un-paused after review", 1),
    ("{s} audit closed, summary to follow", "{s} audit reports open critical findings", -1),
]


def make(seed: int, days: int, start: str):
    rng = np.random.default_rng(seed)
    t0 = pd.Timestamp(start)
    minutes = days * 1440
    stories, bars = [], []
    n = 0
    for symbol in SYMBOLS:
        drift = np.zeros(minutes + 600)
        when = np.sort(rng.choice(minutes - 120, size=int(days * 9), replace=False))
        for m in when:
            n += 1
            kind = rng.choice(["good", "bad", "dull", "flip"], p=[0.33, 0.33, 0.16, 0.18])
            published = t0 + pd.Timedelta(minutes=int(m))
            lag = int(np.clip(rng.lognormal(1.3, 0.9), 1, 45))
            received = published + pd.Timedelta(minutes=lag)
            if kind == "flip":
                first, final, sign = FLIPS[rng.integers(len(FLIPS))]
                edited = published + pd.Timedelta(minutes=int(rng.integers(6, 40)))
                texts = [(published, received, first)]
                edit_lag = pd.Timedelta(minutes=int(np.clip(rng.lognormal(1.3, 0.9), 1, 45)))
                texts.append((edited, max(edited + edit_lag, received), final))
            else:
                pool, sign = {"good": (GOOD, 1), "bad": (BAD, -1), "dull": (DULL, 0)}[kind]
                texts = [(published, received, pool[rng.integers(len(pool))])]
            for revision, (p, r, text) in enumerate(texts):
                stories.append((f"S{n:04d}", revision, symbol, p, r, text.format(s=symbol)))
            size = sign * rng.gamma(4.0, IMPACT / 4.0)
            after = np.arange(300)
            drift[m : m + 300] += size * np.exp(-after / TAU) / TAU
        steps = drift[:minutes] + rng.normal(0, NOISE, minutes)
        price = {"KELP": 4.2, "ORSA": 31.0, "VANT": 0.87}[symbol] * np.exp(np.cumsum(steps))
        for m in range(BAR - 1, minutes, BAR):
            bars.append((t0 + pd.Timedelta(minutes=m + 1), symbol, round(float(price[m]), 6)))
    news = pd.DataFrame(
        stories, columns=["story", "revision", "symbol", "published_at", "received_at", "text"]
    ).sort_values(["received_at", "story", "revision"])
    table = pd.DataFrame(bars, columns=["time", "symbol", "close"]).sort_values(["time", "symbol"])
    return news, table


IMPACT, TAU, NOISE = 0.0036, 12.0, 0.00035
FMT = "%Y-%m-%dT%H:%MZ"

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA
    for prefix, seed, days, start in [("train_", 11, 40, "2026-01-05"), ("", 29, 14, "2026-03-02")]:
        headlines, prices = make(seed, days, start)
        headlines.to_csv(out / f"{prefix}headlines.csv", index=False, date_format=FMT)
        prices.to_csv(out / f"{prefix}bars.csv", index=False, date_format=FMT)
