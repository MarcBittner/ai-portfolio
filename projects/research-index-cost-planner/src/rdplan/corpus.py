import random

FIELDS = {
    "aerospace": ["turbine", "airfoil", "composite", "fuselage", "thrust", "hypersonic", "avionics", "titanium", "fatigue", "propellant"],
    "genomics": ["sequencing", "crispr", "genome", "transcript", "variant", "methylation", "assembly", "plasmid", "expression", "enhancer"],
    "oncology": ["tumor", "immunotherapy", "biomarker", "metastasis", "checkpoint", "xenograft", "carcinoma", "adjuvant", "antibody", "trial"],
    "autonomy": ["lidar", "planning", "perception", "odometry", "controller", "simulation", "fleet", "obstacle", "mapping", "sensor"],
    "batteries": ["anode", "electrolyte", "lithium", "cathode", "dendrite", "solid-state", "cycling", "separator", "silicon", "impedance"],
}
METHODS = ["robust", "scalable", "low-cost", "high-throughput", "adaptive", "self-supervised", "in-situ", "modular"]
ACTIONS = ["improves", "reduces", "predicts", "characterizes", "stabilizes", "accelerates", "detects"]
GENERAL = ["measurement", "model", "system", "method", "process", "analysis", "design", "validation", "pipeline", "material"]
ORGS = [f"{a} {b}" for a in ("Northwind", "Aldercrest", "Meridian", "Halcyon", "Ironbridge", "Solace", "Tidewater", "Quillon")
        for b in ("Labs", "Institute", "Systems", "Research", "Dynamics")]


def generate(n: int, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    names = list(FIELDS)
    out = []
    for i in range(n):
        field = rng.choice(names)
        terms = FIELDS[field]
        subj, sec = rng.sample(terms, 2)
        kind = "paper" if rng.random() < 0.6 else "patent"
        title = f"{rng.choice(METHODS).title()} {subj} {rng.choice(GENERAL)} for {sec} {rng.choice(GENERAL)}"
        sentences = [
            f"We {rng.choice(['present', 'describe', 'claim'])} a {rng.choice(METHODS)} {rng.choice(GENERAL)} that "
            f"{rng.choice(ACTIONS)} {rng.choice(terms)} {rng.choice(GENERAL)}.",
            f"The {subj} {rng.choice(GENERAL)} {rng.choice(ACTIONS)} {rng.choice(terms)} across {rng.choice(terms)} {rng.choice(GENERAL)}.",
        ]
        out.append({
            "id": f"{'P' if kind == 'paper' else 'T'}{i:06d}",
            "kind": kind,
            "year": rng.randint(2015, 2026),
            "org": rng.choice(ORGS),
            "field": field,
            "title": title,
            "abstract": " ".join(sentences),
            "cites": int(rng.paretovariate(1.4)) - 1,
        })
    return out
