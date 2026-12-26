"""The research version, as handed over. Prints one row per bar: time, symbol, position, pnl."""

import re
import sys
from pathlib import Path

import pandas as pd

DATA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "data"
THRESHOLD, COST_BPS, NOTIONAL = 1.5, 5, 100_000

news = pd.read_csv(DATA / "headlines.csv", parse_dates=["published_at", "received_at"])
bars = pd.read_csv(DATA / "bars.csv", parse_dates=["time"])
weights = pd.read_csv(DATA / "model.csv", index_col="token")["weight"].to_dict()


def score(text):
    return sum(weights.get(w, 0.0) for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()))


stories = news.sort_values("revision").groupby("story").agg(
    symbol=("symbol", "first"),
    time=("published_at", "min"),
    text=("text", "last"),
)
stories["score"] = stories["text"].map(score)

out = []
for symbol, px in bars.groupby("symbol"):
    px = px.sort_values("time").reset_index(drop=True)
    mine = stories[stories["symbol"] == symbol]
    hour = pd.Timedelta(minutes=60)
    raw = px["time"].map(lambda t: mine.loc[(mine["time"] > t - hour) & (mine["time"] <= t), "score"].sum())
    z = (raw - raw.mean()) / raw.std()
    px["position"] = (z > THRESHOLD).astype(int) - (z < -THRESHOLD).astype(int)
    returns = px["close"].pct_change()
    turnover = px["position"].diff().fillna(px["position"]).abs()
    px["pnl"] = NOTIONAL * ((px["position"] * returns).fillna(0) - turnover * COST_BPS / 10_000)
    out.append(px)

result = pd.concat(out).sort_values(["time", "symbol"])
result["time"] = result["time"].dt.strftime("%Y-%m-%dT%H:%MZ")
result[["time", "symbol", "position", "pnl"]].to_csv(sys.stdout, index=False, float_format="%.6f")
