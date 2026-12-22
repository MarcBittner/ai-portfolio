"""Invented meal-subscription world: a dish catalogue, rotating weekly menus and subscribers with hidden tastes."""

from dataclasses import dataclass

import numpy as np

CUISINES = ["Mediterranean", "Mexican", "Japanese", "Indian", "Italian", "Thai", "American", "Korean"]
PROTEINS = ["chicken", "beef", "seafood", "pork", "plant"]
TAGS = ["high-protein", "low-carb", "vegetarian", "balanced-glp1", "comfort"]
STYLES = {"chicken": ["Lemon herb chicken", "Charred chicken"], "beef": ["Braised short rib", "Seared steak"], "seafood": ["Miso salmon", "Garlic shrimp"],
          "pork": ["Slow pork shoulder", "Glazed pork loin"], "plant": ["Crispy tofu", "Roasted chickpea"]}
SIDES = ["bowl", "plate", "with greens", "with rice", "with roasted vegetables", "stew"]

N_DISHES, MENU_SIZE, WEEKS, PICKS, N_SUBS = 160, 36, 8, 5, 5000


@dataclass
class World:
    dishes: list[dict]
    menus: np.ndarray  # week -> dish ids
    taste: np.ndarray  # subscriber x attribute, hidden from the ranker
    picks: np.ndarray  # subscriber x week x PICKS dish ids
    late: np.ndarray
    tenure: np.ndarray


def attributes(dish: dict) -> np.ndarray:
    v = np.zeros(len(CUISINES) + len(PROTEINS) + len(TAGS) + 1)
    v[CUISINES.index(dish["cuisine"])] = 1
    v[len(CUISINES) + PROTEINS.index(dish["protein"])] = 1
    for t in dish["tags"]:
        v[len(CUISINES) + len(PROTEINS) + TAGS.index(t)] = 1
    v[-1] = dish["spice"] / 3
    return v


def make_dishes(rng: np.random.Generator) -> list[dict]:
    out, seen = [], set()
    while len(out) < N_DISHES:
        c, p = CUISINES[rng.integers(len(CUISINES))], PROTEINS[rng.integers(len(PROTEINS))]
        name = f"{c} {STYLES[p][rng.integers(2)].lower()} {SIDES[rng.integers(len(SIDES))]}"
        if name in seen:
            continue
        seen.add(name)
        tags = [t for t in ("low-carb", "balanced-glp1", "comfort") if rng.random() < 0.22]
        if p == "plant":
            tags.append("vegetarian")
        if p != "plant" and rng.random() < 0.45:
            tags.append("high-protein")
        out.append({"id": len(out), "name": name, "cuisine": c, "protein": p, "tags": tags, "spice": int(rng.integers(4)), "appeal": float(rng.normal(0, 0.6))})
    return out


def utilities(taste: np.ndarray, attrs: np.ndarray, appeal: np.ndarray) -> np.ndarray:
    return taste @ attrs.T + appeal


def choose(rng: np.random.Generator, util: np.ndarray, k: int = PICKS) -> np.ndarray:
    """Gumbel top-k: each row picks k distinct items with probability rising in utility."""
    return np.argsort(-(util + rng.gumbel(size=util.shape)), axis=1)[:, :k]


def build(seed: int = 7) -> World:
    rng = np.random.default_rng(seed)
    dishes = make_dishes(rng)
    attrs = np.array([attributes(d) for d in dishes])
    appeal = np.array([d["appeal"] for d in dishes])
    nc, np_, nt = len(CUISINES), len(PROTEINS), len(TAGS)
    taste = np.zeros((N_SUBS, attrs.shape[1]))
    for i in range(N_SUBS):
        taste[i, rng.choice(nc, 2, replace=False)] = rng.uniform(1.0, 2.2, 2)
        taste[i, nc + rng.choice(np_, 2, replace=False)] = rng.uniform(0.6, 1.8, 2)
        taste[i, nc + np_ + rng.integers(nt)] = rng.uniform(0.6, 1.6)
        taste[i, -1] = rng.normal(0, 1.0)
    menus = np.array([rng.choice(N_DISHES, MENU_SIZE, replace=False) for _ in range(WEEKS)])
    picks = np.stack([menus[w][choose(rng, utilities(taste, attrs[menus[w]], appeal[menus[w]]))] for w in range(WEEKS)], axis=1)
    return World(dishes, menus, taste, picks, rng.binomial(8, 0.08, N_SUBS), rng.integers(1, 60, N_SUBS))
