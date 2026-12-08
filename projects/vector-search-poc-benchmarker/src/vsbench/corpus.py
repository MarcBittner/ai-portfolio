"""Synthetic prospects: a corpus with one metadata field, labelled queries, and call notes.

Everything is generated from a fixed seed, so the benchmark and the eval reproduce to the digit.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace

FILLER = ["please", "note", "that", "this", "applies", "after", "the", "next", "scheduled", "review", "and", "is", "reported", "in", "the", "monthly", "summary", "for", "every", "account", "owner", "who", "requested", "a", "copy"]

SKELETONS = (
    "When a {a} problem appears, check the {b} setting before you change the {c}.",
    "The {a} report is generated nightly and lists every {b} that touched a {c}.",
    "Staff can escalate a {a} case to the {b} team if the {c} stays unresolved.",
    "A {a} change needs written approval, a {b} record and a short {c} note.",
    "Most {a} questions are answered by the {b} guide and the {c} checklist.",
    "If the {a} fails twice, the {b} is paused and the {c} owner is told.",
    "Every {a} is kept with its {b} so a later {c} review can reproduce it.",
    "Support does not edit a {a} directly; it opens a {b} request for the {c}.",
)


@dataclass(frozen=True)
class Doc:
    id: str
    text: str
    meta: str


@dataclass(frozen=True)
class Query:
    id: str
    text: str
    gold: str
    filter_value: str | None


@dataclass(frozen=True)
class Prospect:
    id: str
    title: str
    summary: str
    notes: str
    filter_field: str
    filter_values: tuple[str, ...]
    docs: tuple[Doc, ...]
    queries: tuple[Query, ...]
    prod_docs: int
    monthly_queries: int
    precomputed_dim: int | None = None
    defect: str = "none"
    topics: dict[str, list[str]] = field(default_factory=dict, compare=False)


SPECS = {
    "helpdesk-kb": dict(
        title="Support knowledge base",
        summary="A SaaS vendor's help articles, filtered by product line.",
        field="product",
        values=("billing", "api", "mobile", "admin"),
        n_docs=240, sent=(6, 9), prod_docs=4_000_000, monthly=3_000_000, seed=11,
        notes=("Call notes: 4 million help articles, product is the only filter. They need "
               "recall of at least 0.95 against exact search, p95 latency under 40 ms, and read "
               "spend under 900 dollars a month at about 3 million queries a month."),
        topics={
            "refund": ["refund", "credit", "chargeback", "invoice", "proration", "receipt", "reversal", "dispute"],
            "webhook": ["webhook", "retry", "endpoint", "signature", "payload", "delivery", "timeout", "replay"],
            "login": ["password", "reset", "session", "token", "lockout", "device", "passkey", "recovery"],
            "sso": ["saml", "directory", "provisioning", "assertion", "metadata", "domain", "claim", "mapping"],
            "export": ["export", "archive", "csv", "download", "schedule", "bucket", "manifest", "snapshot"],
            "limits": ["quota", "throttle", "burst", "ceiling", "window", "header", "backoff", "allowance"],
            "mobile": ["push", "badge", "install", "update", "offline", "crash", "permission", "handset"],
            "audit": ["audit", "trail", "actor", "retention", "evidence", "log", "review", "entry"],
            "seats": ["seat", "license", "invite", "revoke", "owner", "role", "transfer", "workspace"],
            "tax": ["vat", "tax", "exemption", "certificate", "region", "rate", "registration", "filing"],
        },
    ),
    "contract-clauses": dict(
        title="Contract clause library",
        summary="A legal-tech vendor's clause library, filtered by jurisdiction. Long documents.",
        field="jurisdiction",
        values=("US", "EU", "UK", "APAC"),
        n_docs=200, sent=(12, 17), prod_docs=800_000, monthly=400_000, seed=23,
        notes=("Call notes: 800 thousand contract clauses, jurisdiction is the only filter. "
               "Recall of at least 0.9 against exact search, p95 under 60 ms, read spend "
               "under 30 dollars a month at about 400 thousand queries a month."),
        topics={
            "indemnity": ["indemnity", "liability", "cap", "damages", "carve-out", "claim", "notice", "defence"],
            "termination": ["termination", "cure", "breach", "notice", "renewal", "expiry", "wind-down", "survival"],
            "privacy": ["controller", "processor", "subprocessor", "transfer", "breach", "notification", "erasure"],
            "payment": ["invoice", "net-days", "interest", "late-fee", "currency", "set-off", "dispute", "remittance"],
            "ip": ["licence", "ownership", "derivative", "moral-right", "assignment", "royalty", "escrow", "source"],
            "confidential": ["confidential", "disclosure", "residuals", "compelled", "return", "destruction", "term"],
            "warranty": ["warranty", "remedy", "disclaimer", "fitness", "merchantability", "defect", "repair"],
            "law": ["governing", "venue", "arbitration", "seat", "injunction", "waiver", "service"],
            "force": ["force-majeure", "pandemic", "strike", "outage", "mitigation", "suspension"],
            "audit": ["audit", "inspection", "records", "frequency", "auditor", "cost", "remediation"],
        },
    ),
    "retail-catalog": dict(
        title="Retail product catalog",
        summary="A retailer's product catalog, filtered by sales region. Product feed from three systems.",
        field="region",
        values=("AMER", "EMEA", "APAC"),
        n_docs=240, sent=(5, 8), prod_docs=20_000_000, monthly=12_000_000, seed=37,
        notes=("Call notes: 20 million catalog entries, region is the only filter, and the feed is "
               "merged from three systems. Recall of at least 0.9 against exact search, p95 "
               "under 50 ms, read spend under 6000 dollars a month at about 12 million queries a "
               "month."),
        topics={
            "shoes": ["sneaker", "sole", "lace", "cushion", "arch", "grip", "mesh", "midsole"],
            "jackets": ["jacket", "shell", "hood", "zipper", "lining", "insulation", "seam", "cuff"],
            "kitchen": ["skillet", "lid", "handle", "nonstick", "induction", "oven", "enamel", "rim"],
            "audio": ["headphone", "driver", "bluetooth", "earcup", "codec", "battery", "mic", "foam"],
            "camping": ["tent", "pole", "fly", "stake", "vestibule", "groundsheet", "guyline", "pack"],
            "bikes": ["frame", "derailleur", "cassette", "brake", "rotor", "tyre", "saddle", "crank"],
            "beauty": ["serum", "moisturiser", "spf", "fragrance", "patch", "toner", "cleanser", "pump"],
            "toys": ["puzzle", "block", "magnet", "figure", "board", "dice", "sticker", "plush"],
            "garden": ["planter", "trowel", "hose", "nozzle", "soil", "trellis", "pruner", "mulch"],
            "office": ["desk", "monitor", "arm", "keyboard", "chair", "lumbar", "cable", "riser"],
        },
    ),
}

ADJ = ["amber", "brisk", "calm", "dusk", "ember", "fable", "gentle", "hollow", "ivory", "jolly", "keen", "lunar", "mellow", "noble", "opal", "pale", "quiet", "rapid", "sable", "tidy"]
NOUN = ["anchor", "bridge", "canyon", "dune", "engine", "forge", "garden", "harbor", "island", "jetty", "kettle", "ledger", "meadow", "needle", "orchard"]
UNITS = ("requests", "days", "items", "megabytes", "attempts", "hours")


def _words(rng: random.Random, topic_words: list[str], other: list[str]) -> tuple[str, str, str]:
    pool = topic_words if rng.random() < 0.7 else other
    a, b = rng.sample(topic_words, 2)
    c = rng.choice(pool)
    return a, b, c


def build(prospect_id: str) -> Prospect:
    s = SPECS[prospect_id]
    rng = random.Random(s["seed"])
    names = list(s["topics"])
    pairs = [(a, n) for a in ADJ for n in NOUN]
    rng.shuffle(pairs)
    docs: list[Doc] = []
    queries: list[Query] = []
    for i in range(s["n_docs"]):
        topic = names[i % len(names)]
        words = s["topics"][topic]
        other = s["topics"][rng.choice([n for n in names if n != topic])]
        value = s["values"][rng.randrange(len(s["values"]))]
        adj, noun = pairs[i]
        key, kw2 = rng.sample(words, 2)
        unit = rng.choice(UNITS)
        fact = (f"For the {adj} {noun} plan the {key} limit is {rng.randint(11, 990)} {unit}, "
                f"owned by the {kw2} team.")
        n_sent = rng.randint(*s["sent"])
        sents = [rng.choice(SKELETONS).format(
            a=_words(rng, words, other)[0], b=_words(rng, words, other)[1],
            c=_words(rng, words, other)[2]) for _ in range(n_sent)]
        sents.insert(rng.randrange(len(sents) + 1), fact)
        tail = " ".join(rng.choices(FILLER, k=rng.randint(4, 9)))
        text = " ".join(sents) + f" {tail}."
        docs.append(Doc(f"d{i:03d}", text, value))
        if i % 6 == 0:
            distract = " ".join(rng.sample(s["topics"][rng.choice(names)], 2))
            q = f"{key} limit {adj} {noun} plan {distract}"
            queries.append(Query(f"q{len(queries):02d}", q, f"d{i:03d}",
                                 value if len(queries) % 5 else None))
    return Prospect(
        id=prospect_id, title=s["title"], summary=s["summary"], notes=s["notes"],
        filter_field=s["field"], filter_values=tuple(s["values"]), docs=tuple(docs),
        queries=tuple(queries), prod_docs=s["prod_docs"], monthly_queries=s["monthly"],
        topics=s["topics"],
    )


DRIFT_SPELLINGS = {"EMEA": ("emea", "EMEA ", "Emea"), "AMER": ("amer", "Amer"),
                   "APAC": ("apac ", "Apac")}


def inject(p: Prospect, defect: str) -> Prospect:
    """Return a copy of ``p`` carrying one known ingestion defect (used by the broken sample
    prospect and by the eval)."""
    rng = random.Random(f"{p.id}:{defect}")
    if defect == "none":
        return p
    if defect == "metadata_drift":
        docs = []
        for d in p.docs:
            variants = DRIFT_SPELLINGS.get(d.meta) or (d.meta.lower(), d.meta + " ")
            docs.append(replace(d, meta=rng.choice(variants)) if rng.random() < 0.45 else d)
        return replace(p, docs=tuple(docs), defect=defect)
    if defect == "dim_mismatch":
        return replace(p, precomputed_dim=384, defect=defect)
    if defect == "duplicate_flood":
        docs = list(p.docs)
        extra = []
        for k, d in enumerate(rng.sample(docs, len(docs) // 3)):
            extra.append(replace(d, id=f"{d.id}-dup{k}"))
        return replace(p, docs=tuple(docs + extra), defect=defect)
    raise ValueError(f"unknown defect {defect}")


DEFECTS = ("none", "metadata_drift", "dim_mismatch", "duplicate_flood")

SAMPLE_DEFECT = {"retail-catalog": "metadata_drift"}


def sample(prospect_id: str) -> Prospect:
    return inject(build(prospect_id), SAMPLE_DEFECT.get(prospect_id, "none"))


def sample_ids() -> list[str]:
    return list(SPECS)
