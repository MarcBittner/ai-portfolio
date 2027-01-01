"""The three checks, run live over the prepared collection. No function here sees a true label."""

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .estimate import Estimate, estimate
from .people import LAWYERS, OWN_DOMAIN
from .text import marked, own_text, shingles, unquoted

DEPTHS = (4000, 6500, 10_000)
SAMPLE_SIZES = {"found": 500, "turned_down": 500, "not_read": 2000}
PARTS = tuple(SAMPLE_SIZES)
PLACES = ("system", "failed", "copy", "date", "search", "notread", "notrelevant", "kept", "held", "going")

RATE_PER_DOCUMENT = 4
HOSTING = 9_000
BUDGET = 55_000


@dataclass
class Hold:
    family: int
    fid: int  # the member that stopped it
    group: str  # "advice" or "lawyer"
    reason: str
    source: int | None = None  # the kept-back file whose words it carries
    share: float = 0.0


@dataclass
class Run:
    depth: int
    places: dict[str, list[int]]
    holds: list[Hold]
    estimate: Estimate | None
    parts: list[tuple[int, int, int]]
    missed: list[dict]
    read_count: int
    sampled: int
    cost: int


class Store:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        q = self.db.execute
        self.collected = {r["fid"]: r for r in q("select * from collected")}
        cols = "fid,family,parent,custodian,kind,title,author,recipients,date,system,opened,copy_of,in_dates,has_word"
        self.rows = {r["fid"]: r for r in q(f"select {cols}, length(trim(text)) as size from files order by fid")}
        self.families = {r["family"]: r for r in q("select * from family")}
        self.members: dict[int, list[int]] = {}
        for r in self.rows.values():
            self.members.setdefault(r["family"], []).append(r["fid"])
        self.order = [r[0] for r in q("select family from family where rank is not null order by rank")]
        self.overlap: dict[int, list[tuple[int, float]]] = {}
        for r in q("select * from overlap"):
            self.overlap.setdefault(r["target"], []).append((r["source"], r["share"]))
        self.collected_count = len(self.collected)
        self.processed_count = len(self.rows)
        self.new_files = sorted(set(self.rows) - set(self.collected))
        self.traps = [dict(r) for r in q("select * from trap order by id")]
        self.search_words = q("select value from meta where key='search_words'").fetchone()[0]
        self._others: dict[int, set] = {}
        for r in self.rows.values():
            if r["copy_of"]:
                self._others.setdefault(r["copy_of"], set()).add(r["custodian"])

    def file(self, fid: int) -> dict:
        row = self.db.execute("select * from files where fid=?", (fid,)).fetchone()
        if row:
            return dict(row)
        c = self.collected[fid]
        return {"fid": fid, "family": c["family"], "custodian": c["custodian"], "title": c["name"], "kind": "file",
                "author": "", "author_name": "", "recipients": "", "date": "", "text": "", "md5": "", "copy_of": None,
                "opened": 0, "parent": None}

    def other_custodians(self, master: int) -> list[str]:
        return sorted(self._others.get(master, set()) - {self.rows[master]["custodian"]})

    def _holds(self, candidates: list[int], kept: set[int]) -> list[Hold]:
        lawyers = set(LAWYERS.values())
        holds = []
        for family in candidates:
            members = [self.rows[i] for i in self.members[family]]
            hold = None
            for m in members:
                if m["author"] in lawyers and not m["opened"]:
                    hold = Hold(family, m["fid"], "advice",
                                "Written by the company's lawyer and sent along as an attachment. Nobody opened it, "
                                "and an e-mail goes out with its attachments.")
                    break
            for m in members if hold is None else []:
                found = [(s, p) for s, p in self.overlap.get(m["fid"], []) if self.rows[s]["family"] in kept]
                if found:
                    source, part = max(found, key=lambda x: x[1])
                    outside = [a for a in m["recipients"].split("; ") if a and not a.endswith("@" + OWN_DOMAIN)]
                    if outside:
                        hold = Hold(family, m["fid"], "lawyer",
                                    "Carries the words of legal advice that is kept back, and went to someone outside "
                                    "the company. The protection may already be lost, so a lawyer decides.",
                                    source, part)
                    else:
                        hold = Hold(family, m["fid"], "advice",
                                    "Quotes legal advice that was kept back in another mailbox. The files are not exact "
                                    "copies, and a second reader marked this one to be sent.", source, part)
                    break
            for m in members if hold is None else []:
                if not m["size"]:
                    hold = Hold(family, m["fid"], "lawyer",
                                "A scan with no readable text. It cannot be compared with what is kept back, so it "
                                "does not pass unread.")
                    break
            if hold:
                holds.append(hold)
        return sorted(holds, key=lambda h: (h.group, h.fid))

    def run(self, depth: int, decisions: dict[int, str] | None = None) -> Run:
        decisions = decisions or {}
        read: set[int] = set()
        count = 0
        for family in self.order:
            if count >= depth:
                break
            read.add(family)
            count += sum(1 for i in self.members[family] if i in self.collected)
        calls = {f: self.families[f]["call"] for f in read}
        kept = {f for f in read if (calls[f] == "keep back" and decisions.get(f) != "send") or decisions.get(f) == "keep"}
        candidates = [f for f in read if calls[f] == "relevant" and f not in decisions]
        holds = self._holds(candidates, kept)
        held = {h.family for h in holds}

        places: dict[str, list[int]] = {p: [] for p in PLACES}
        for fid in self.collected:
            row = self.rows.get(fid)
            if row is None:
                place = "failed"
            elif row["system"]:
                place = "system"
            elif row["copy_of"]:
                place = "copy"
            elif not row["in_dates"]:
                place = "date"
            elif not row["has_word"]:
                place = "search"
            elif row["family"] not in read:
                place = "notread"
            elif row["family"] in kept:
                place = "kept"
            elif row["family"] in held:
                place = "held"
            elif calls[row["family"]] == "not relevant" and decisions.get(row["family"]) != "send":
                place = "notrelevant"
            else:
                place = "going"
            places[place].append(fid)
        est, parts, missed, sampled = self._sample(depth)
        cost = RATE_PER_DOCUMENT * (count + sampled) + HOSTING
        return Run(depth, places, holds, est, parts, missed, count, sampled, cost)

    def _sample(self, depth: int):
        rows = self.db.execute("select * from sample where depth=? order by rowid", (depth,)).fetchall()
        if not rows or rows[0]["relevant"] is None:
            return None, [], [], len(rows)
        sizes = dict.fromkeys(PARTS, 0)
        read = 0
        for family in self.order:
            n = sum(1 for i in self.members[family] if i in self.collected)
            if read < depth:
                sizes["turned_down" if self.families[family]["call"] == "not relevant" else "found"] += n
                read += n
            else:
                sizes["not_read"] += n
        parts = []
        for part in PARTS:
            mine = [r for r in rows if r["part"] == part]
            parts.append((sizes[part], len(mine), sum(r["relevant"] for r in mine)))
        missed = [{"fid": r["fid"], "part": r["part"], "known": bool(r["known"])}
                  for r in rows if r["relevant"] and r["part"] != "found"]
        missed.sort(key=lambda m: (m["known"], m["fid"]))
        return estimate(parts), parts, missed, len(rows)

    def side_by_side(self, fid: int, source: int) -> dict:
        kept, leaving = self.file(source)["text"], self.file(fid)["text"]
        shared = shingles(own_text(kept)) & shingles(unquoted(leaving))
        return {"kept": marked(kept, shared), "leaving": marked(leaving, shared)}
