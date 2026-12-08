"""Detection layers: exemptions, robust-z anomaly score, graph clustering, a small supervised model, and the combined verdict."""

import math
import statistics
from collections import defaultdict
from dataclasses import dataclass, field

from botdetect.gen import ABUSIVE
from botdetect.store import FEATS, Traffic

ANOMALY_THRESHOLD = 4.0
ANOMALY_FEATS = ["l_req", "l_dl", "l_list", "n_ip", "gap_cv", "seq", "share_dc"]
MIN_CLUSTER = 5
COTARGET_COS = 0.7
COTARGET_MASS = 8.0
REPEAT_MIN = 5
MAX_GROUP = 120
CLF_P = 0.9
COMMON_REPO = 120


def exempt_reason(r: dict) -> str | None:
    if r["auth"] == "token" and r["registered"]:
        return "registered integration (token auth)"
    if r["share_crawler_ua"] >= 0.99 and r["share_verified"] >= 0.99:
        return "declared research crawler, every request from a verified range"
    return None


def spoof_flag(r: dict) -> bool:
    return r["share_crawler_ua"] >= 0.99 and r["share_verified"] < 0.5


def robust_scores(rows: dict[str, dict]) -> dict[str, float]:
    z: dict[str, dict[str, float]] = {k: {} for k in rows}
    for f in ANOMALY_FEATS:
        vals = [r[f] for r in rows.values()]
        med = statistics.median(vals)
        mad = statistics.median(abs(v - med) for v in vals) * 1.4826
        scale = max(mad, statistics.pstdev(vals) * 0.25, 1e-3)
        for k, r in rows.items():
            z[k][f] = min(20.0, abs(r[f] - med) / scale)
    return {k: math.fsum(sorted(v.values(), reverse=True)[:3]) / 3 for k, v in z.items()}


class _UF:
    def __init__(self, items):
        self.p = {i: i for i in items}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def build_edges(t: Traffic) -> list[tuple[str, str, str]]:
    rows = t.rows
    edges: list[tuple[str, str, str]] = []
    by_fp: dict[str, list[str]] = defaultdict(list)
    by_burst: dict[tuple[str, int], list[str]] = defaultdict(list)
    for a, r in rows.items():
        by_fp[r["fp"]].append(a)
        by_burst[(r["email_domain"], int(r["signup_t"] // 600))].append(a)
    for kind, groups in (("shared_device", by_fp.values()), ("signup_burst", by_burst.values())):
        for g in groups:
            if kind == "signup_burst" and len(g) < MIN_CLUSTER:
                continue
            edges += [(g[0], x, kind) for x in g[1:]]
    full = t.interacted()
    df: dict[int, int] = defaultdict(int)
    for s in full.values():
        for repo in s:
            df[repo] += 1
    sets = {a: {x for x in s if df[x] <= COMMON_REPO} for a, s in full.items()}
    sets = {a: s for a, s in sets.items() if len(s) >= 2}
    idf = {repo: math.log(len(rows) / (1 + n)) for repo, n in df.items()}
    norm = {a: math.sqrt(math.fsum(idf[x] ** 2 for x in s)) for a, s in sets.items()}
    inv: dict[int, list[str]] = defaultdict(list)
    for a, s in sets.items():
        for repo in s:
            inv[repo].append(a)
    seen: set[tuple[str, str]] = set()
    for members in inv.values():
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                if (a, b) in seen:
                    continue
                seen.add((a, b))
                shared = sets[a] & sets[b]
                mass = math.fsum(idf[x] ** 2 for x in shared)
                if mass >= COTARGET_MASS and mass / (norm[a] * norm[b]) >= COTARGET_COS:
                    edges.append((a, b, "co_target"))
    heavy: dict[int, list[str]] = defaultdict(list)
    for a, repo in t.repeated(REPEAT_MIN):
        heavy[repo].append(a)
    for g in heavy.values():
        if MIN_CLUSTER <= len(g) <= MAX_GROUP:
            edges += [(g[0], x, "repeat_download") for x in g[1:]]
    return edges


def components(ids, edges) -> list[list[str]]:
    uf = _UF(ids)
    for a, b, _ in edges:
        uf.union(a, b)
    comp: dict[str, list[str]] = defaultdict(list)
    for a in ids:
        comp[uf.find(a)].append(a)
    return sorted((sorted(m) for m in comp.values() if len(m) >= MIN_CLUSTER), key=lambda m: (-len(m), m[0]))


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, x))))


@dataclass
class Classifier:
    mu: list[float] = field(default_factory=list)
    sd: list[float] = field(default_factory=list)
    w: list[float] = field(default_factory=list)
    b: float = 0.0

    def x(self, r: dict) -> list[float]:
        return [(r[f] - m) / s for f, m, s in zip(FEATS, self.mu, self.sd, strict=True)]

    def p(self, r: dict) -> float:
        return _sigmoid(sum(w * v for w, v in zip(self.w, self.x(r), strict=True)) + self.b)

    @classmethod
    def fit(cls, rows: list[dict], epochs: int = 150, lr: float = 0.3, l2: float = 0.01) -> "Classifier":
        c = cls()
        cols = [[r[f] for r in rows] for f in FEATS]
        c.mu = [statistics.fmean(v) for v in cols]
        c.sd = [statistics.pstdev(v) or 1.0 for v in cols]
        c.w = [0.0] * len(FEATS)
        xs = [c.x(r) for r in rows]
        ys = [1.0 if r["truth"] in ABUSIVE else 0.0 for r in rows]
        n = len(xs)
        for _ in range(epochs):
            gw = [0.0] * len(FEATS)
            gb = 0.0
            for x, y in zip(xs, ys, strict=True):
                e = _sigmoid(sum(w * v for w, v in zip(c.w, x, strict=True)) + c.b) - y
                for j, v in enumerate(x):
                    gw[j] += e * v
                gb += e
            c.w = [w - lr * (g / n + l2 * w) for w, g in zip(c.w, gw, strict=True)]
            c.b -= lr * gb / n
        return c


def labelled_sample(rows: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """A fixed third of accounts stand in for past enforcement labels; the rest are held out."""
    train, test = [], []
    for a, r in rows.items():
        (train if int(a[1:], 16) % 3 == 0 else test).append(r)
    return train, test


@dataclass
class Result:
    campaign: int
    scores: dict[str, float]
    probs: dict[str, float]
    edges: list[tuple[str, str, str]]
    clusters: list[dict]
    verdict: dict[str, str]
    exempt: dict[str, str]
    spoofed: list[str]
    evidence_nodes: dict[str, set[str]]


def run(t: Traffic, clf: Classifier) -> Result:
    rows = t.rows
    scores = robust_scores(rows)
    probs = {a: clf.p(r) for a, r in rows.items()}
    exempt = {a: why for a, r in rows.items() if (why := exempt_reason(r))}
    spoofed = sorted(a for a, r in rows.items() if spoof_flag(r))
    edges = build_edges(t)
    ev_nodes: dict[str, set[str]] = defaultdict(set)
    for a, b, k in edges:
        ev_nodes[k] |= {a, b}
    verdict = {a: "clean" for a in rows}
    clusters = []
    for i, members in enumerate(components(list(rows), edges), 1):
        ex = [m for m in members if m in exempt]
        live = [m for m in members if m not in exempt]
        mset = set(members)
        counts: dict[str, int] = defaultdict(int)
        for a, _b, k in edges:
            if a in mset:
                counts[k] += 1
        benign = len(ex) >= len(members) / 2 or len(live) < MIN_CLUSTER
        c = {"id": f"C{i}", "members": members, "live": live, "exempt": ex, "benign": benign, "edge_types": dict(counts)}
        clusters.append(c)
        for m in members:
            verdict[m] = "exempt_automation" if m in exempt else ("coordinated_automation_exempt" if benign else "coordinated")
    for a, r in rows.items():
        if a in exempt:
            verdict[a] = "exempt_automation"
        elif verdict[a] == "clean":
            if scores[a] >= ANOMALY_THRESHOLD and r["seq"] >= 0.5 and r["interact"] < 0.05:
                verdict[a] = "scraper_suspect"
            elif probs[a] >= CLF_P:
                verdict[a] = "model_suspect"
    return Result(t.campaign, scores, probs, edges, clusters, verdict, exempt, spoofed, ev_nodes)
