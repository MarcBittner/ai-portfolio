"""Loads the traces into SQLite and scores each wafer twice: in NumPy and in the product's SQL."""
import os
import re
import sqlite3
import tempfile
import threading
from importlib import resources
from pathlib import Path

import numpy as np

from . import data, notebook
from .rules import Wafer

SQL = {m[1]: m[2].strip() for m in re.finditer(
    r"-- name: (\w+)\n(.*?)(?=\n-- name:|\Z)",
    resources.files(__package__).joinpath("product.sql").read_text(), re.DOTALL)}
CUTS = {"shipped": SQL["window_as_shipped"], "fixed": SQL["window_fixed"]}
COMMON = "common"


class Store:
    """Read-only once built, so visitors can share it and a restart rebuilds the same numbers."""

    def __init__(self, path: Path | None = None):
        self.path = path or Path(os.environ.get("TMPDIR", tempfile.gettempdir())) / f"rollout-desk-{os.getpid()}.db"
        self.path.unlink(missing_ok=True)
        self.models: dict[str, dict] = {}
        self.meta: dict[str, list[tuple]] = {}
        self.scores: dict[tuple[str, str, str], np.ndarray] = {}
        self.today: dict[str, np.ndarray] = {}
        with sqlite3.connect(self.path) as db:
            db.executescript("PRAGMA journal_mode = OFF; PRAGMA synchronous = OFF; PRAGMA cache_size = -16000;"
                             + SQL["schema"])
            self._build(db)
        db.close()

    def _build(self, db) -> None:
        found = {}
        for number, fab in enumerate(data.FABS, 1):
            wafers, tr = data.fab_rows(fab, number)
            self.meta[fab.id] = wafers
            db.executemany("INSERT INTO wafer VALUES (?,?,?,?,?,?,?)", wafers)
            db.executemany("INSERT INTO trace VALUES (?,?,?,?,?,?,?)", zip(
                tr["wafer"].tolist(), tr["n"].tolist(), tr["t"].tolist(), tr["step"].tolist(),
                *tr["x"].T.tolist(), strict=True))
            _, x = notebook.features(tr["t"], tr["wafer"], tr["step"], tr["x"])
            found[fab.id] = x
            setup = np.array([w[4] for w in wafers], dtype=bool)
            self.models[fab.id] = notebook.fit(x[setup])
            db.execute("INSERT INTO today_limit VALUES (?,?,?,?)", (fab.id, 40 + fab.gauge_offset, 0.6, 20.0))
        self.models[COMMON] = self.models[data.LAB]
        for name, m in self.models.items():
            db.executemany("INSERT INTO centre VALUES (?,?,?)", [(name, f, v) for f, v in enumerate(m["mean"].tolist())])
            db.executemany("INSERT INTO inverse VALUES (?,?,?,?)", [
                (name, f, g, p) for f, row in enumerate(m["inverse"].tolist()) for g, p in enumerate(row)])
        for cut, window in CUTS.items():
            db.execute(SQL["features"].replace("{window}", window), {"cut": cut})
        for fab in data.FABS:
            for model in (COMMON, fab.id):
                self.scores["notebook", fab.id, model] = notebook.score(found[fab.id], self.models[model])
                for cut in CUTS:
                    rows = db.execute(SQL["score"], {"cut": cut, "model": model, "fab": fab.id}).fetchall()
                    self.scores[cut, fab.id, model] = np.array([r[1] for r in rows])
            self.today[fab.id] = np.array([r[1] for r in db.execute(SQL["today"], {"fab": fab.id})], dtype=bool)
        db.commit()

    def wafers(self, fab: str, kinds) -> tuple[list[Wafer], float]:
        """The fab's wafers and the alarm limit with this work done."""
        model = fab if "own" in kinds else COMMON
        product = self.scores["fixed" if "window" in kinds else "shipped", fab, model]
        prototype = self.scores["notebook", fab, model]
        limit = self.models[model]["limit"]
        setup = np.array([m[4] for m in self.meta[fab]], dtype=bool)
        if "raise" in kinds:  # only the set-up lots are used, or the limit would be tuned on its own exam
            limit = max(limit, float(prototype[setup].max()))
        return [Wafer(m[2], bool(m[4]), bool(m[5]), float(a), float(b), bool(t)) for m, a, b, t in zip(
            self.meta[fab], prototype, product, self.today[fab], strict=True)], limit

    def trace(self, wafer: int) -> dict:
        with sqlite3.connect(f"file:{self.path}?mode=ro", uri=True) as db:
            rows = db.execute("SELECT n, t, step, pressure, reflected, helium FROM trace WHERE wafer = ? ORDER BY n",
                              (wafer,)).fetchall()
            cuts = {name: [len(x), *np.round(np.mean([r[1:] for r in x], axis=0), 2).tolist()] for name, x in (
                (name, db.execute(window + " AND s.wafer = ?",
                                  (wafer,)).fetchall()) for name, window in CUTS.items())}
        db.close()
        return {"rows": rows, "cuts": cuts}


_lock = threading.Lock()
_store: Store | None = None


def store() -> Store:
    global _store
    with _lock:
        if _store is None:
            _store = Store()
        return _store


def ready() -> bool:
    return _store is not None
