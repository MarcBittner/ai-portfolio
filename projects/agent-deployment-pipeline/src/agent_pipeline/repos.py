"""The preloaded repositories and the seeded variants the eval scores against."""

from __future__ import annotations

import copy
import random

from .checks import BY_ID, Files
from .files import clean_repo

MAIN_DEFECTS = ["MOD-IAM", "CI-OIDC", "CI-PIN", "AUTH-ALG", "MOD-CONSUME"]

REPOS = {
    "reference-agent-service": {
        "name": "reference-agent-service",
        "summary": "A Streamlit agent app and its OpenTofu module, workflow and auth, ready to go to production. Five problems are seeded.",
        "defects": MAIN_DEFECTS,
    },
    "hardened-reference": {
        "name": "hardened-reference",
        "summary": "The same repository with nothing wrong: the control case; every gate should pass.",
        "defects": [],
    },
}


def seed(ids: list[str]) -> Files:
    f = clean_repo()
    for i in ids:
        BY_ID[i].mutate(f)
    return f


def get_repo(rid: str) -> Files:
    return seed(REPOS[rid]["defects"])  # type: ignore[arg-type]


def variants(n: int = 24) -> list[dict]:
    rng = random.Random(7)
    out = []
    order = sorted(BY_ID)
    for i in range(n):
        extra = rng.sample([c for c in order if c != order[i % len(order)]], rng.choice([0, 1, 1, 2]))
        ids = sorted({order[i % len(order)], *extra})
        out.append({"id": f"case{i:02d}", "files": seed(ids), "defects": ids})
    return out


def eval_cases() -> list[dict]:
    cases = [{"id": r, "files": get_repo(r), "defects": sorted(v["defects"])} for r, v in REPOS.items()]  # type: ignore[arg-type]
    return copy.deepcopy(cases) + variants()
