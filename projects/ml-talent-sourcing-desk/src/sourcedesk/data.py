"""Invented candidates and open roles. Seeded, so every run and every test sees the same pool."""
import random

SOURCES = {
    "profile": "Professional network profile",
    "github": "GitHub repositories",
    "papers": "Conference papers and talks",
    "community": "Open-source and community",
}

SEGMENTS = ["Consumer fintech", "Retail bank", "Large tech platform", "AI research lab", "Marketplace", "University lab"]

REQS = {
    "research": {
        "title": "Research Scientist, LLM evaluation",
        "team": "Applied research",
        "min_years": 4,
        "musts": [
            {"id": "llm", "label": "Language models", "terms": ["llm", "language model", "transformer"]},
            {"id": "eval", "label": "Evaluation work", "terms": ["evaluation", "benchmark", "eval harness"]},
            {"id": "phd", "label": "PhD", "terms": []},
        ],
    },
    "fraud": {
        "title": "Machine Learning Engineer, fraud and risk",
        "team": "Risk platform",
        "min_years": 3,
        "musts": [
            {"id": "risk", "label": "Fraud or risk models", "terms": ["fraud", "anomaly detection", "risk scoring"]},
            {"id": "serving", "label": "Real-time serving", "terms": ["real-time", "streaming", "low latency"]},
            {"id": "graph", "label": "Graph methods", "terms": ["graph", "entity resolution"]},
        ],
    },
    "experiment": {
        "title": "Data Scientist, experimentation",
        "team": "Product analytics",
        "min_years": 3,
        "musts": [
            {"id": "causal", "label": "Causal inference", "terms": ["causal", "uplift", "difference-in-differences"]},
            {"id": "ab", "label": "A/B testing", "terms": ["a/b", "experimentation", "sequential testing"]},
            {"id": "python", "label": "Python", "terms": ["python"]},
        ],
    },
}

# Each artifact is (kind of source, title). The words a sourcer needs usually sit here, not in the headline.
WORK = {
    "research": [
        ("github", "Open eval harness for LLM tool use"),
        ("github", "Transformer fine-tuning recipes with held-out evaluation"),
        ("papers", "NeurIPS workshop paper: where language model benchmark scores mislead"),
        ("papers", "ICML paper: evaluation of LLM judges against human raters"),
        ("community", "Maintainer of a public benchmark for long-context language model recall"),
        ("papers", "ACL talk: compressing transformer attention"),
    ],
    "fraud": [
        ("github", "Streaming fraud features with low latency joins"),
        ("github", "Graph neural network for entity resolution in payments"),
        ("papers", "KDD paper: graph anomaly detection on transaction networks"),
        ("community", "Top finish in a public fraud detection competition, notebook on leakage"),
        ("papers", "PyData talk: real-time risk scoring without training-serving skew"),
        ("github", "Python library for anomaly detection on event streams, real-time mode"),
    ],
    "experiment": [
        ("github", "Python package for sequential testing in A/B experiments"),
        ("github", "Uplift modelling examples in Python"),
        ("papers", "PyData talk: causal inference when you cannot randomise"),
        ("community", "Blog series on difference-in-differences and experimentation pitfalls, with Python code"),
        ("papers", "KDD paper: variance reduction for online experimentation"),
        ("community", "Answers on causal forests in a public statistics forum"),
    ],
}

SPECIFIC_HEADLINE = {
    "research": "Research Scientist working on LLM evaluation",
    "fraud": "ML Engineer, fraud models in real-time",
    "experiment": "Data Scientist, causal inference and A/B testing, Python",
}
VAGUE_HEADLINE = ["Data Scientist", "Machine Learning Engineer", "Applied Scientist", "Member of Technical Staff",
                  "Software Engineer", "Senior Analyst"]

FIRST = ["Ada", "Bram", "Chiara", "Dmitri", "Esi", "Farid", "Greta", "Hana", "Ines", "Joaquin", "Kofi", "Lena",
         "Mateo", "Nadia", "Omar", "Priya", "Quinn", "Rafa", "Sana", "Tomas", "Uma", "Viktor", "Wen", "Yara", "Zeynep"]
LAST = ["Abara", "Brandt", "Castell", "Duarte", "Eklund", "Faraday", "Grieg", "Haldane", "Ibarra", "Jovanovic",
        "Kettering", "Lindqvist", "Marwah", "Novak", "Oyelaran", "Petrakis", "Quist", "Rosales", "Sundaram", "Tanaka",
        "Umeh", "Varga", "Whitlock", "Yildiz", "Zamora"]
PLACES = ["San Francisco", "New York", "Seattle", "Remote US", "Toronto", "London", "Berlin"]


def build_pool(size: int = 240, seed: int = 11) -> list[dict]:
    rng = random.Random(seed)
    names = rng.sample([f"{f} {last}" for f in FIRST for last in LAST], size)
    pool = []
    for i, name in enumerate(names):
        area = list(WORK)[i % 3]
        years = rng.randint(1, 12)
        segment = rng.choice(SEGMENTS)
        work = rng.sample(WORK[area], rng.choice([0, 1, 1, 2, 2, 3]))
        headline = SPECIFIC_HEADLINE[area] if rng.random() < 0.18 else rng.choice(VAGUE_HEADLINE)
        phd = area == "research" and rng.random() < 0.55 or rng.random() < 0.08
        traces = {"profile": f"{headline}. {segment}, {years} years." + (" PhD." if phd else "")}
        for source, title in work:
            traces[source] = f"{traces[source]} | {title}" if source in traces else title
        pool.append({"id": f"c{i:03d}", "name": name, "headline": headline, "segment": segment, "years": years,
                     "place": rng.choice(PLACES), "phd": phd, "traces": traces,
                     "work": [{"source": s, "title": t} for s, t in work]})
    return pool


POOL = build_pool()

FUNNEL = {
    "research": {"Sourced": 140, "Contacted": 96, "Replied": 14, "Screen passed": 8, "Onsite": 4},
    "fraud": {"Sourced": 180, "Contacted": 150, "Replied": 46, "Screen passed": 13, "Onsite": 9},
    "experiment": {"Sourced": 120, "Contacted": 52, "Replied": 17, "Screen passed": 10, "Onsite": 6},
}
# The share of each stage this desk plans on reaching the next one.
PLAN = {"Contacted": 0.75, "Replied": 0.25, "Screen passed": 0.5, "Onsite": 0.6}
MESSAGE_TEST = {"A": {"label": "Opens with the role", "sent": 62, "replies": 7},
                "B": {"label": "Opens with their work", "sent": 58, "replies": 18}}
