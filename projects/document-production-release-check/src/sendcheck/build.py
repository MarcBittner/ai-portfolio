"""Build time: process the collection, rank it, compare texts and draw the samples into one SQLite file."""

import hashlib
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

from . import gen
from .checks import DEPTHS, SAMPLE_SIZES
from .people import LAWYERS, PRESS
from .text import own_text, shingles, unquoted

SEARCH_WORDS = ["CV-40", "forty", "blue body", "blue ones", "supply agreement", "buyer", "shortfall", "leak", "late",
                "casting", "resin", "return"]
SEARCH = re.compile(r"\b(" + "|".join(SEARCH_WORDS) + ")", re.IGNORECASE)
DATES = (str(gen.START), str(gen.END))
TRAIN_FILES = 800
CONTAINED = 0.5
BOILERPLATE_FAMILIES = 150

SCHEMA = """
create table collected(fid integer primary key, family int, custodian text, name text);
create table files(fid integer primary key, family int, parent int, custodian text, kind text, title text,
  author text, author_name text, recipients text, date text, text text, md5 text, system int, opened int,
  copy_of int, in_dates int, has_word int);
create table family(family integer primary key, call text, rank int, score real, first_batch int);
create table overlap(source int, target int, share real);
create table sample(depth int, fid int, part text, relevant int, known int);
create table meta(key text primary key, value text);
create table trap(family int, id text, expect text, what text);
"""


def content(f: dict) -> str:
    return "\x1f".join((f["kind"], f["author"], f["to"], f["title"], f["date"], f["text"]))


def process(files: list[dict]) -> list[dict]:
    """Unpack and read every file. A file that cannot be opened is skipped without a word."""
    out = []
    for f in files:
        if f["flag"]:
            continue
        row = dict(f)
        if f["kind"] == "zip":
            row["text"] = f["packed"]
            out.append(row)
            out.append(dict(row, fid=100_000 + f["fid"], kind="unpacked document", title="packed.docx",
                            parent=f["parent"]))
            continue
        out.append(row)
    return out


def families(rows: list[dict]) -> dict[int, list[dict]]:
    out: dict[int, list[dict]] = defaultdict(list)
    for row in rows:
        out[row["family"]].append(row)
    return out


def rank(up: dict, calls: dict, first_batch: set, seed: int) -> dict[int, float]:
    """The first review by software: TF-IDF and logistic regression, taught by what readers coded."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    rows = [r for members in up.values() for r in members]
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    x = vec.fit_transform([r["title"] + "\n" + r["text"] for r in rows])
    train = [i for i, r in enumerate(rows) if r["family"] in first_batch]
    y = [calls[rows[i]["family"]] != "not relevant" for i in train]
    model = LogisticRegression(C=1.0, random_state=seed, max_iter=1000).fit(x[train], y)
    scores: dict[int, float] = {}
    for r, p in zip(rows, model.predict_proba(x)[:, 1]):
        scores[r["family"]] = max(float(p), scores.get(r["family"], 0.0))
    return scores


def overlaps(up: dict, calls: dict) -> list[tuple[int, int, float]]:
    """Where the own words of a lawyer, or of anything kept back, stand inside another document."""
    rows = [r for members in up.values() for r in members]
    by_shingle = {r["fid"]: shingles(unquoted(r["text"])) for r in rows}
    public: set = set()
    seen: Counter = Counter()
    for r in rows:
        if r["author"] == PRESS:
            public |= by_shingle[r["fid"]]
        seen.update(by_shingle[r["fid"]])
    # Text that stands in very many documents is a footer or a signature, not advice.
    common = {s for s, n in seen.items() if n > BOILERPLATE_FAMILIES}
    lawyers = set(LAWYERS.values())
    sources = {}
    for r in rows:
        if r["author"] in lawyers or calls[r["family"]] == "keep back":
            own = shingles(own_text(r["text"])) - public - common
            if len(own) >= 8:
                sources[r["fid"]] = (r["family"], own)
    index: dict = defaultdict(list)
    for fid, (_, own) in sources.items():
        for s in own:
            index[s].append(fid)
    found = []
    for r in rows:
        hits: Counter = Counter()
        for s in by_shingle[r["fid"]]:
            hits.update(index.get(s, ()))
        for source, n in hits.items():
            family, own = sources[source]
            if family != r["family"] and n >= 8 and n / len(own) >= CONTAINED:
                found.append((source, r["fid"], round(n / len(own), 3)))
    return sorted(found)


def known_already(fid: int, text_of: dict, index: dict) -> bool:
    mine = shingles(unquoted(text_of[fid]))
    if not mine:
        return False
    hits: Counter = Counter()
    for s in mine:
        hits.update(index.get(s, ()))
    return bool(hits) and max(hits.values()) / len(mine) >= 0.6


def draw_samples(up: dict, order: list[int], calls: dict, truth: dict | None, seed: int) -> list[tuple]:
    text_of = {r["fid"]: r["text"] for members in up.values() for r in members}
    out = []
    for depth in DEPTHS:
        parts: dict[str, list[int]] = {"found": [], "turned_down": [], "not_read": []}
        read = 0
        for family in order:
            fids = [r["fid"] for r in up[family] if r["fid"] < 100_000]
            if read < depth:
                parts["turned_down" if calls[family] == "not relevant" else "found"] += fids
                read += len(fids)
            else:
                parts["not_read"] += fids
        index: dict = defaultdict(list)
        for fid in parts["found"]:
            for s in shingles(unquoted(text_of[fid])):
                index[s].append(fid)
        rng = random.Random(seed * 1000 + depth)
        drawn = [(fid, part) for part, fids in parts.items()
                 for fid in rng.sample(fids, min(SAMPLE_SIZES[part], len(fids)))]
        # The expert sees one mixed pile: no part, no coding.
        rng.shuffle(drawn)
        for fid, part in drawn:
            relevant = None if truth is None else int(truth[fid])
            known = int(bool(relevant) and part != "found" and known_already(fid, text_of, index))
            out.append((depth, fid, part, relevant, known))
    return out


_SAME = object()


def build(path: Path, made: gen.Maker | None = None, truth=_SAME, seed: int = 7) -> None:
    made = made or gen.generate(seed)
    truth = made.truth if truth is _SAME else truth
    rows = process(made.files)
    fams = families(rows)
    first_master: dict[str, int] = {}
    master_fid: dict[int, int] = {}
    up: dict[int, list[dict]] = {}
    for family, members in fams.items():
        for r in members:
            r["md5"] = hashlib.md5(content(r).encode()).hexdigest()
        whole = hashlib.md5("".join(r["md5"] for r in members).encode()).hexdigest()
        master = first_master.setdefault(whole, family)
        head = members[0]
        in_dates = DATES[0] <= head["date"] <= DATES[1]
        has_word = any(SEARCH.search(r["title"] + " " + r["text"]) for r in members)
        for i, r in enumerate(members):
            r["in_dates"], r["has_word"], r["copy_of"] = int(in_dates), int(has_word), None
            if master != family:
                r["copy_of"] = fams[master][i]["fid"]
            master_fid[r["fid"]] = r["copy_of"]
        if master == family and in_dates and has_word and not head["system"]:
            up[family] = members

    rng = random.Random(seed)
    first_batch = {f for f in made.training if f in up}
    count = sum(len(up[f]) for f in first_batch)
    rest = [f for f in up if f not in first_batch]
    rng.shuffle(rest)
    while count < TRAIN_FILES:
        f = rest.pop()
        first_batch.add(f)
        count += len(up[f])

    scores = rank(up, made.calls, first_batch, seed)
    order = sorted(up, key=lambda f: (f not in first_batch, -scores[f], f))

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    db.executemany("insert into collected values(?,?,?,?)",
                   [(f["fid"], f["family"], f["custodian"], f["title"]) for f in made.files])
    db.executemany(
        "insert into files values(:fid,:family,:parent,:custodian,:kind,:title,:author,:author_name,:to,:date,:text,"
        ":md5,:system,:opened,:copy_of,:in_dates,:has_word)", rows)
    position = {f: i for i, f in enumerate(order)}
    db.executemany("insert into family values(?,?,?,?,?)",
                   [(f, made.calls[f], position.get(f), scores.get(f), int(f in first_batch)) for f in fams])
    db.executemany("insert into overlap values(?,?,?)", overlaps(up, made.calls))
    db.executemany("insert into sample values(?,?,?,?,?)", draw_samples(up, order, made.calls, truth, seed))
    db.executemany("insert into trap values(?,?,?,?)", [(f, *t) for f, t in made.trap_of.items()])
    db.execute("insert into meta values('search_words', ?)", (", ".join(SEARCH_WORDS),))
    db.commit()
    db.close()


if __name__ == "__main__":
    build(Path(sys.argv[1]))
