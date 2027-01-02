"""The simple count: TF-IDF over pages and title words, newer pages counting more, cosine closeness."""

import re

import numpy as np

from . import world


def _words(title):
    return re.findall(r"[a-z0-9]+", title.lower())


WORDS = sorted({w for _, title in world.PAGES for w in _words(title)})
_ID = {w: i for i, w in enumerate(WORDS)}
N_PAGES = len(world.PAGES)
SIZE = N_PAGES + len(WORDS)
TITLE_WORDS = [[_ID[w] for w in _words(title)] for _, title in world.PAGES]
# page -> which columns it fills: itself, then its title words.
_PAGE = np.zeros((N_PAGES, SIZE), np.float32)
_TITLE = np.zeros((N_PAGES, SIZE), np.float32)
for _p, _ws in enumerate(TITLE_WORDS):
    _PAGE[_p, _p] = 1
    for _w in _ws:
        _TITLE[_p, N_PAGES + _w] += 1

DEFAULT = {"halflife": 14, "log": True, "word_weight": 1.0}


def today(day):
    """Days before the first day of the week that is asked about."""
    return world.DAYS + 1 - day


def fit_idf(train):
    seen = np.zeros(SIZE)
    for v in train:
        pages = sorted({p for _, p in v["views"]})
        seen += ((_PAGE[pages] + _TITLE[pages]).sum(axis=0) > 0)
    return np.log((1 + len(train)) / (1 + seen)) + 1


def vector(views, idf, settings=DEFAULT):
    pages = np.array([p for _, p in views], int)
    if not len(pages):
        return np.zeros(SIZE, np.float32)
    age = np.array([today(d) for d, _ in views], float)
    weight = np.ones(len(pages)) if settings["halflife"] is None else 0.5 ** (age / settings["halflife"])
    per_page = np.bincount(pages, weights=weight, minlength=N_PAGES).astype(np.float32)
    used = np.flatnonzero(per_page)
    x = per_page[used] @ _PAGE[used] + settings["word_weight"] * (per_page[used] @ _TITLE[used])
    if settings["log"]:
        x = np.log1p(x)
    x = (x * idf).astype(np.float32)
    return x / (np.linalg.norm(x) or 1)


def matrix(visitors, idf, settings=DEFAULT, last=None):
    return np.stack([vector(v["views"][-last:] if last else v["views"], idf, settings) for v in visitors])
