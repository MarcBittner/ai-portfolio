"""A mastering run (match, assign canonical IDs, pick survivors) and the checks that decide whether it may publish."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import combinations

from . import master, match, quality
from .synth import FIELDS, Record


@dataclass(frozen=True)
class Config:
    id: str
    title: str
    change: str
    threshold: float
    shared_domain_guard: bool
    ranking: str
    blank_is_missing: bool
    sources: tuple[str, ...]


BASE = ("crm", "registry", "web_crawl")
ALL = BASE + ("vendor_feed",)
PUBLISHED = Config("published", "Current production", "Three sources, no vendor feed.",
                   7.0, True, "trusted_then_fresh", True, BASE)
RUNS = {
    c.id: c
    for c in (
        Config("run-a", "Run A: add the vendor feed, loosen matching",
               "Adds the vendor feed, lowers the threshold to 4.0, links any two companies on one domain, "
               "and lets the freshest value win.", 4.0, False, "freshest_wins", False, ALL),
        Config("run-b", "Run B: add the vendor feed, guarded",
               "Adds the vendor feed at threshold 6.0, requires a matching name before a shared domain links, "
               "treats empty strings as missing, and ranks by source trust before age.",
               6.0, True, "trusted_then_fresh", True, ALL),
    )
}


@dataclass
class Result:
    config: Config
    records: list[Record]
    pairs: list
    cluster_of: dict[str, str]
    canonical: dict[str, str]
    redirects: dict[str, str]
    split: list[str]
    claims: list[dict]
    winners: list[dict]
    disagreements: list[dict]
    metrics: list[dict]


def _assign_ids(cluster_of: dict[str, str], previous: dict[str, str]) -> tuple[dict, dict, list]:
    """Keep published IDs. A cluster holding several keeps the oldest and redirects the rest."""
    groups: dict[str, list[str]] = {}
    for record_id, root in cluster_of.items():
        groups.setdefault(root, []).append(record_id)
    canonical, redirects, claimed, split = {}, {}, set(), []
    for root in sorted(groups):
        ids = groups[root]
        held = sorted({previous[i] for i in ids if i in previous})
        free = [h for h in held if h not in claimed]
        split += [h for h in held if h in claimed]
        chosen = free[0] if free else f"ID-{min(ids)}" + ("-2" if held else "")
        claimed.add(chosen)
        for other in free[1:]:
            redirects[other] = chosen
            claimed.add(other)
        for i in ids:
            canonical[i] = chosen
    return canonical, redirects, split


def execute(config: Config, records: list[Record], previous: dict[str, str],
            decisions: dict[tuple[str, str], bool]) -> Result:
    scoped = [r for r in records if r.source in config.sources]
    ids = {r.id for r in scoped}
    pairs = match.candidate_pairs(scoped, config.shared_domain_guard)
    vetoes = set()
    if config.shared_domain_guard:
        companies = sorted((r for r in scoped if r.kind == "company"), key=lambda r: r.id)
        vetoes = {(a.id, b.id) for a, b in combinations(companies, 2) if match.veto(a, b)}
    cluster_of = match.cluster(scoped, pairs, config.threshold,
                               {k: v for k, v in decisions.items() if k[0] in ids and k[1] in ids}, vetoes)
    canonical, redirects, split = _assign_ids(cluster_of, previous)
    claim_rows = master.claims(scoped, canonical)
    sql = master.survivor_sql(config.ranking, config.blank_is_missing)
    winners = master.on_duckdb(claim_rows, sql)
    differ = master.disagreements(winners, master.on_sqlite(claim_rows, sql))
    return Result(config, scoped, pairs, cluster_of, canonical, redirects, split, claim_rows, winners, differ,
                  quality.measure(scoped, cluster_of))


def coverage(published: Result, candidate: Result, kind: str) -> dict[str, tuple[int, int]]:
    """For published profiles: how many had a usable value in each field, and how many of those still do."""
    had = {(w["canonical_id"], w["field"]) for w in published.winners if w["value"]}
    has = {(w["canonical_id"], w["field"]) for w in candidate.winners if w["value"]}
    ids = {published.canonical[r.id] for r in published.records if r.kind == kind}
    out = {}
    for f in FIELDS[kind]:
        before = [i for i in ids if (i, f) in had]
        out[f] = (len(before), sum(1 for i in before if (candidate.redirects.get(i, i), f) in has))
    return out


def gate(candidate: Result, published: Result) -> list[dict]:
    was = {(m["kind"], m["segment"]): m for m in published.metrics}
    # Recall is compared on the records production already had, so a new source cannot hide a regression.
    same = {(m["kind"], m["segment"]): m for m in quality.measure(published.records, candidate.cluster_of)}
    low = [f"{m['kind']} {m['segment']} {m['precision']:.1%}" for m in candidate.metrics if m["precision"] < 0.97]
    lost = [f"{k} {s} {was[k, s]['recall']:.1%} to {same[k, s]['recall']:.1%}"
            for k, s in was if same[k, s]["recall"] < was[k, s]["recall"] - 0.005]
    drops = [f"{kind} {f} blank on {before - kept} of {before}"
             for kind in FIELDS for f, (before, kept) in coverage(published, candidate, kind).items()
             if before - kept > 0.02 * before]
    gone = {published.canonical[r.id] for r in published.records} - set(candidate.canonical.values())
    orphaned = sorted(gone - set(candidate.redirects))
    checks = [
        ("Precision is at least 97% in every segment", low, "below the floor"),
        ("Recall on existing records does not fall", lost, "segments lost links"),
        ("Published profiles keep their field values (at most 2% lose one)", drops, "fields lost values"),
        ("Every published ID still resolves and none is split", orphaned + candidate.split, "IDs broken"),
        ("Both SQL engines pick the same survivors",
         [f"{d['canonical_id']} {d['field']}" for d in candidate.disagreements], "values differ"),
    ]
    return [
        {"check": name, "passed": not found,
         "detail": "ok" if not found else f"{len(found)} {what}: " + ", ".join(found[:4])
         + (" ..." if len(found) > 4 else "")}
        for name, found, what in checks
    ]


def summary(config: Config) -> dict:
    return asdict(config)
