"""What one press of the button does: both methods, live, on the visitors to be found."""

import json
from pathlib import Path

import numpy as np

from . import count, net, score, world

HERE = Path(__file__).resolve().parent
KNOWN = {"3": 3, "10": 10, "all": None}
# A page is rare when under this share of training visitors read it. Two of them make a visitor a rare case.
RARE_SHARE, RARE_PAGES, TRAINING = 0.008, 2, dict(world.SETS)["train"]
METHODS = ("count", "model")
# The eight visitors on the page, fixed before training: for each of the first eight plans,
# the lowest-numbered visitor to ask about who did that in the week after.
PREPARED_PLANS = 8


def unpack(data, name):
    ends = data[f"{name}_ends"]
    pages, days, did = data[f"{name}_pages"], data[f"{name}_days"], data[f"{name}_did"]
    starts = np.concatenate([[0], ends[:-1]])
    return [
        {"views": list(zip(days[a:b].tolist(), pages[a:b].tolist())), "did": int(did[i])}
        for i, (a, b) in enumerate(zip(starts, ends))
    ]


def known(views, amount):
    n = KNOWN[amount]
    return views[-n:] if n else views


def is_rare(history, seen):
    return bool(sum(seen[p] < RARE_SHARE * TRAINING for _, p in history) >= RARE_PAGES)


def prepared(ask):
    return [next(i for i, v in enumerate(ask) if v["did"] >> plan & 1) for plan in range(PREPARED_PLANS)]


def labels(did):
    return [world.ACTIONS[a] for a in range(len(world.ACTIONS)) if did >> a & 1]


class Engine:
    def __init__(self):
        with np.load(HERE / "data" / "visitors.npz", allow_pickle=False) as f:
            data = {k: f[k] for k in f.files}
        self.find, self.ask = unpack(data, "find"), unpack(data, "ask")
        self.idf, self.seen = data["idf"], data["seen"]
        self.results = json.loads((HERE / "results" / "results.json").read_text())
        self.settings = self.results["count"]["chosen"]
        self.weights = net.load(HERE / "data" / "model.npz")
        self.did = np.array([v["did"] for v in self.find])
        self.vectors = {
            "count": count.matrix(self.find, self.idf, self.settings),
            "model": net.encode(self.weights, [v["views"] for v in self.find]),
        }
        self.people = prepared(self.ask)

    def embed(self, method, histories):
        if method == "model":
            return net.encode(self.weights, histories)
        return np.stack([count.vector(h, self.idf, self.settings) for h in histories])

    def pages_of(self, history):
        return [{"day": d, "site": world.PAGES[p][0], "title": world.PAGES[p][1]} for d, p in history]

    def visitor(self, number, amount):
        visitor = self.ask[self.people[number - 1]]
        shown = known(visitor["views"], amount)
        return {"number": number, "read": len(visitor["views"]), "pages": self.pages_of(shown), "did": labels(visitor["did"])}

    def search(self, number, amount):
        visitor = self.ask[self.people[number - 1]]
        history = known(visitor["views"], amount)
        did = np.array([visitor["did"]])
        lists = {}
        for method in METHODS:
            idx, sims = score.nearest(self.embed(method, [history]), self.vectors[method])
            lists[method] = {
                "found": int(score.hits(did, self.did, idx)[0]),
                "visitors": [
                    {
                        "number": int(i) + 1,
                        "closeness": round(float(s), 3),
                        "did": labels(self.find[i]["did"]),
                        "same": bool(self.find[i]["did"] & visitor["did"]),
                    }
                    for i, s in zip(idx[0], sims[0])
                ],
            }
        best = "model" if lists["model"]["found"] > lists["count"]["found"] else "count"
        return {
            "did": labels(visitor["did"]),
            "lists": lists,
            "use": best,
            "rare": is_rare(history, self.seen),
            "rule": self.rule(history),
            "general": self.results["test"]["rare" if is_rare(history, self.seen) else amount],
            "random_here": round(float(score.at_random(did, self.did)[0]), 1),
        }

    def rule(self, history):
        """The method the rule, chosen on other visitors, would have taken without seeing any outcome."""
        start = self.results["rule"]["from_pages"]["rare" if is_rare(history, self.seen) else "common"]
        return "model" if start is not None and len(history) >= start else "count"

    def why(self, number, amount, method, neighbour):
        history = known(self.ask[self.people[number - 1]]["views"], amount)
        target = self.vectors[method][neighbour - 1]

        def closeness(histories):
            return self.embed(method, histories) @ target

        found = score.why(history, closeness)
        named = {page for page, _ in found}
        rest = [v for v in history if v[1] not in named]
        full, without = closeness([history, rest])
        return {
            "closeness": round(float(full), 3),
            "without": round(float(without), 3) if rest else None,
            "pages": [
                {"site": world.PAGES[p][0], "title": world.PAGES[p][1], "drop": round(drop, 3),
                 "day": max(d for d, page in history if page == p)}
                for p, drop in found
            ],
        }
