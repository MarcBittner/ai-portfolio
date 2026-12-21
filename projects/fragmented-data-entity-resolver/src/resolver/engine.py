"""Linking pipeline state: tokens -> candidate pairs -> rules -> review -> entities -> eval."""
from __future__ import annotations

import threading
import time
from dataclasses import asdict

from resolver import ai
from resolver.data import SOURCES, Dataset, build, true_pairs
from resolver.rules import MERGE, NO_MATCH, REVIEW, Pair, candidates, compare
from resolver.tokens import Tokens, tokenize

PRIORITY = {"crm": 0, "billing": 1, "support": 2}


class UnionFind:
    def __init__(self, items):
        self.p = {i: i for i in items}

    def find(self, i):
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def clusters(ids: list[str], merges: set[tuple[str, str]]) -> list[list[str]]:
    uf = UnionFind(ids)
    for a, b in merges:
        uf.union(a, b)
    out: dict[str, list[str]] = {}
    for i in ids:
        out.setdefault(uf.find(i), []).append(i)
    return sorted((sorted(v) for v in out.values()), key=lambda v: v[0])


def pairs_in(cl: list[list[str]]) -> set[tuple[str, str]]:
    return {(a, b) for c in cl for i, a in enumerate(c) for b in c[i + 1:]}


class Engine:
    sources = SOURCES
    priority = PRIORITY
    golden_fields = ("name", "email", "phone", "dob", "address")
    gate: dict | None = None
    prompt = ai.CUSTOMER

    def __init__(self, seed: int = 7):
        self.lock = threading.Lock()
        self.load(seed)
        self.reset()

    def load(self, seed: int) -> None:
        self.ds: Dataset = build(seed)
        self.raw = {r.id: r for r in self.ds.records}
        self.toks: dict[str, Tokens] = {r.id: tokenize(r) for r in self.ds.records}
        order = [self.toks[r.id] for r in self.ds.records]
        cand = candidates(order)
        self.n_candidates = len(cand)
        self.pairs: dict[tuple[str, str], Pair] = {}
        for i, j in cand:
            p = compare(order[i], order[j])
            self.pairs[(p.a, p.b)] = p
        self.truth = true_pairs(self.ds)

    def reset(self) -> None:
        with self.lock:
            self.decisions: dict[tuple[str, str], str] = {}
            self.proposals: dict[tuple[str, str], ai.Proposal] = {}
            self.audit: list[dict] = []

    def by_decision(self, d: str) -> list[Pair]:
        return sorted((p for p in self.pairs.values() if p.decision == d),
                      key=lambda p: (-p.score, p.a, p.b))

    def propose(self, a: str, b: str) -> ai.Proposal:
        p = self.pairs[(a, b)]
        if p.decision != REVIEW:
            raise KeyError("only grey-zone pairs go to the proposer")
        prop = ai.propose(p, self.toks[a], self.toks[b], self.prompt)
        with self.lock:
            self.proposals[(a, b)] = prop
        return prop

    def decide(self, a: str, b: str, verdict: str, who: str = "reviewer") -> dict:
        p = self.pairs[(a, b)]
        if p.decision != REVIEW or verdict not in ("merge", "no_merge"):
            raise ValueError("bad decision")
        prop = self.proposals.get((a, b)) or self.prompt.heuristic(p)
        entry = {"t": time.strftime("%H:%M:%S", time.gmtime()), "pair": [a, b], "verdict": verdict,
                 "who": who, "proposal": prop.verdict, "proposal_label": prop.label,
                 "overrode_proposal": prop.verdict in ("merge", "no_merge") and prop.verdict != verdict}
        with self.lock:
            self.decisions[(a, b)] = verdict
            self.audit.append(entry)
        return entry

    def merges(self) -> set[tuple[str, str]]:
        m = {(p.a, p.b) for p in self.pairs.values() if p.decision == MERGE}
        m |= {k for k, v in self.decisions.items() if v == "merge"}
        return m

    def entities(self) -> list[dict]:
        ids = [r.id for r in self.ds.records]
        out = []
        for c in clusters(ids, self.merges()):
            members = sorted(c, key=lambda i: (self.priority[self.toks[i].source], i))
            golden = {}
            for field in self.golden_fields:
                for i in members:
                    v = self.toks[i].mask[field]
                    if v != "-":
                        golden[field] = {"value": v, "from": i, "source": self.toks[i].source}
                        break
            links = [{"pair": [p.a, p.b], "rule": p.rule if p.decision == MERGE else "human review",
                      "via": "rule" if p.decision == MERGE else "reviewer"}
                     for p in self.pairs.values()
                     if p.a in c and p.b in c and (p.a, p.b) in self.merges()]
            out.append({"id": f"ENT-{members[0]}", "size": len(c), "records": members,
                        "sources": sorted({self.toks[i].source for i in c}, key=self.priority.get),
                        "golden": golden, "links": links})
        return out

    def view(self, p: Pair) -> dict:
        prop = self.proposals.get((p.a, p.b))
        return {"a": p.a, "b": p.b, "score": p.score, "rule": p.rule, "feats": p.feats,
                "mask": {"a": self.toks[p.a].mask, "b": self.toks[p.b].mask},
                "src": [self.toks[p.a].source, self.toks[p.b].source],
                "proposal": asdict(prop) if prop else asdict(self.prompt.heuristic(p)),
                "proposal_live": bool(prop), "decision": self.decisions.get((p.a, p.b))}

    def queue(self) -> list[dict]:
        return [self.view(p) for p in self.by_decision(REVIEW)]

    def ai_scorecard(self) -> dict:
        rows = [(k, v) for k, v in self.proposals.items() if k in self.pairs]
        decided = [(k, v) for k, v in rows if v.verdict in ("merge", "no_merge")]
        right = sum(1 for k, v in decided if (v.verdict == "merge") == (k in self.truth))
        return {"asked": len(rows), "committed": len(decided), "correct": right,
                "unsure": len(rows) - len(decided),
                "tiers": sorted({v.tier for _, v in rows})}

    def run(self) -> dict:
        n = len(self.ds.records)
        return {"records": n, "sources": {s: sum(1 for r in self.ds.records if r.source == s)
                                          for s in self.sources},
                "all_pairs": n * (n - 1) // 2, "candidates": self.n_candidates,
                "merged_by_rule": len(self.by_decision(MERGE)),
                "review": len(self.by_decision(REVIEW)),
                "rejected": len(self.by_decision(NO_MATCH)),
                "entities": len(self.entities())}
