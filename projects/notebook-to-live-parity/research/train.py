"""Fits the headline model on the earlier 40 days and writes one weight per word to data/model.csv."""

import re
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression

DATA = Path(__file__).resolve().parent.parent / "data"
SYMBOLS = {"kelp", "orsa", "vant"}


def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()) if w not in SYMBOLS]


def fit():
    news = pd.read_csv(DATA / "train_headlines.csv", parse_dates=["published_at"])
    bars = pd.read_csv(DATA / "train_bars.csv", parse_dates=["time"]).pivot(
        index="time", columns="symbol", values="close"
    )
    news = news.sort_values("revision").drop_duplicates("story", keep="last")
    start = bars.index.searchsorted(news["published_at"])
    keep = (start > 0) & (start + 4 < len(bars))
    news, start = news[keep], start[keep]
    up = [bars[s].iloc[i + 4] > bars[s].iloc[i] for s, i in zip(news["symbol"], start, strict=True)]
    words = CountVectorizer(analyzer=tokenize)
    x = words.fit_transform(news["text"])
    model = LogisticRegression(C=1.0, fit_intercept=False).fit(x, up)
    return pd.DataFrame({"token": words.get_feature_names_out(), "weight": model.coef_[0].round(4)})


if __name__ == "__main__":
    fit().to_csv(DATA / "model.csv", index=False)
