"""Clips and dataset versions in LanceDB. Every dataset write is a new Lance table version, so an
old training set stays readable exactly as the model saw it."""

from __future__ import annotations

import tempfile
import threading
from collections import Counter

import lancedb
import pyarrow as pa

from drivedata.corpus import BAD_BATCH, build
from drivedata.embed import DIM, concept_tokens, embed

AGREEMENT_FLOOR = 0.95
FILTERS = ("weather", "time", "road")
TRAIN, EVAL = "perception_train", "safety_eval"
CLIPS = build()
BY_ID = {c.id: c for c in CLIPS}
ROW_SCHEMA = pa.schema([("clip_id", pa.string()), ("drive", pa.string()), ("batch", pa.string())])


def clip_row(clip_id: str) -> dict[str, str]:
    c = BY_ID[clip_id]
    return {"clip_id": c.id, "drive": c.drive, "batch": c.batch}


def split_by_clip() -> tuple[list[str], list[str]]:
    return ([c.id for i, c in enumerate(CLIPS) if i % 5], [c.id for i, c in enumerate(CLIPS) if not i % 5])


def split_by_drive(exclude: set[str]) -> tuple[list[str], list[str]]:
    keep = [c for c in CLIPS if c.batch not in exclude]
    held = {d for i, d in enumerate(sorted({c.drive for c in keep})) if not i % 5}
    return ([c.id for c in keep if c.drive not in held], [c.id for c in keep if c.drive in held])


def batch_agreement() -> dict[str, float]:
    """Share of clips whose human label matches the actor the auto-labeller reads from the clip."""
    hit: Counter[str] = Counter()
    total: Counter[str] = Counter()
    for c in CLIPS:
        total[c.batch] += 1
        hit[c.batch] += c.label in concept_tokens(c.text)
    return {b: round(hit[b] / total[b], 3) for b in sorted(total)}


class Store:
    def __init__(self, path: str | None = None):
        self._tmp = None if path else tempfile.TemporaryDirectory()
        self.db = lancedb.connect(path or self._tmp.name)
        self.lock = threading.RLock()
        vectors = [embed(c.text).tolist() for c in CLIPS]
        schema = pa.schema(
            [("clip_id", pa.string()), ("drive", pa.string()), ("batch", pa.string()),
             ("label", pa.string()), ("text", pa.string()), *[(f, pa.string()) for f in FILTERS],
             ("vector", pa.list_(pa.float32(), DIM))]
        )
        self.clips = self.db.create_table(
            "clips",
            pa.Table.from_pylist(
                [{**clip_row(c.id), "label": c.label, "text": c.text,
                  **{f: c.attrs[f] for f in FILTERS}, "vector": v} for c, v in zip(CLIPS, vectors, strict=True)],
                schema=schema,
            ),
            mode="overwrite",
        )
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.history: dict[str, list[dict]] = {}
            self.models: list[dict] = []
            for name in (TRAIN, EVAL):
                self.db.create_table(name, schema=ROW_SCHEMA, mode="overwrite")
            train, held = split_by_clip()
            self.commit(TRAIN, train, "initial set, split by clip")
            self.commit(EVAL, held, "initial set, split by clip")
            self.register_model()

    def search(self, query: str, k: int = 12, **filters: str | None) -> list[dict]:
        where = " AND ".join(
            f"{f} = '{v}'" for f, v in filters.items() if f in FILTERS and v and v.isalpha()
        )
        q = self.clips.search(embed(query).tolist()).distance_type("cosine")
        if where:
            q = q.where(where, prefilter=True)
        cols = ["clip_id", "drive", "batch", "label", "text"]
        return [
            {**{c: r[c] for c in cols}, "score": round(1 - r["_distance"], 3)}
            for r in q.select([*cols, "_distance"]).limit(k).to_list()
        ]

    def commit(self, name: str, clip_ids: list[str], note: str, append: bool = False) -> dict:
        with self.lock:
            table = self.db.open_table(name)
            have = set(self.rows(name)) if append else set()
            new = [i for i in dict.fromkeys(clip_ids) if i not in have]
            data = pa.Table.from_pylist([clip_row(i) for i in new], schema=ROW_SCHEMA)
            table.add(data, mode="append" if append else "overwrite")
            versions = self.history.setdefault(name, [])
            entry = {"version": len(versions) + 1, "lance_version": table.version,
                     "rows": table.count_rows(), "note": note}
            versions.append(entry)
            return entry

    def rows(self, name: str, version: int | None = None) -> list[str]:
        with self.lock:
            table = self.db.open_table(name)
            if version is not None:
                table.checkout(self.history[name][version - 1]["lance_version"])
            return table.to_arrow().column("clip_id").to_pylist()

    def diff(self, name: str, a: int, b: int) -> dict:
        old, new = set(self.rows(name, a)), set(self.rows(name, b))
        return {"added": len(new - old), "removed": len(old - new), "kept": len(old & new)}

    def register_model(self) -> dict:
        with self.lock:
            model = {"model": f"perception-{len(self.models) + 1}",
                     TRAIN: self.history[TRAIN][-1]["version"], EVAL: self.history[EVAL][-1]["version"]}
            self.models.append(model)
            return model

    def gates(self) -> list[dict]:
        with self.lock:
            train, held = self.rows(TRAIN), self.rows(EVAL)
            shared = {BY_ID[i].drive for i in train} & {BY_ID[i].drive for i in held}
            agree = batch_agreement()
            bad = sorted({BY_ID[i].batch for i in train + held if agree[BY_ID[i].batch] < AGREEMENT_FLOOR})
            return [
                {"gate": "no drive in both training and safety eval", "pass": not shared,
                 "detail": f"{len(shared)} drives on both sides"},
                {"gate": f"every label batch agrees at least {AGREEMENT_FLOOR:.0%}", "pass": not bad,
                 "detail": ", ".join(f"{b} agrees {agree[b]:.0%}" for b in bad) or "no batch below the floor"},
            ]

    def impact(self, batch: str = BAD_BATCH) -> dict:
        """Walk lineage forward: label batch -> drives -> clips -> dataset versions -> models."""
        with self.lock:
            clips = {c.id for c in CLIPS if c.batch == batch}
            touched = []
            for name, versions in self.history.items():
                for v in versions:
                    n = len(clips.intersection(self.rows(name, v["version"])))
                    if n:
                        touched.append({"dataset": name, "version": v["version"], "clips": n})
            keys = {(t["dataset"], t["version"]) for t in touched}
            return {
                "batch": batch, "clips": len(clips), "agreement": batch_agreement().get(batch),
                "drives": sorted({BY_ID[i].drive for i in clips}), "datasets": touched,
                "models": [m["model"] for m in self.models if any((d, m[d]) in keys for d in (TRAIN, EVAL))],
            }

    def rebuild(self) -> dict:
        with self.lock:
            bad = {b for b, a in batch_agreement().items() if a < AGREEMENT_FLOOR}
            train, held = split_by_drive(bad)
            note = f"split by drive, quarantined {', '.join(sorted(bad))}"
            self.commit(TRAIN, train, note)
            self.commit(EVAL, held, note)
            return self.register_model()

    def state(self) -> dict:
        with self.lock:
            datasets = {}
            for name, versions in self.history.items():
                ids = self.rows(name)
                datasets[name] = {"versions": versions, "coverage": {
                    f: dict(Counter(BY_ID[i].attrs[f] for i in ids)) for f in ("actor", "time", "weather")}}
            return {"datasets": datasets, "models": self.models, "gates": self.gates()}
