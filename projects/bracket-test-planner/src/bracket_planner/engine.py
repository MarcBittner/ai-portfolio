"""Made-up printed brackets, a small Gaussian process, three picking rules and a leak check."""

import math
import random
from functools import lru_cache

# key, label, unit, low, high
SHAPE = (
    ("wall", "Wall thickness", "mm", 1.5, 5.0),
    ("rib", "Rib height", "mm", 0.0, 12.0),
    ("fillet", "Corner radius", "mm", 0.5, 6.0),
    ("hole", "Hole diameter", "mm", 4.0, 12.0),
)
SEED = 20261230
CATALOGUE = 180
START = 5
MAX_BUDGET = 15
RUNS = 200
NOISE = 0.25  # kN, scatter between two breaks of the same shape
SPREAD = 1.7  # kN, how far strength is expected to sit from the average
LENGTH = 0.36  # how far one result carries, as a share of each measure's range
TOP = 5  # "strong" = one of the five best of the catalogue
RULES = ("best", "unsure", "balanced")
RULE_NAMES = {"best": "Best guess", "unsure": "Most uncertain", "balanced": "Balanced"}
KAPPA = 1.5


def truth(s):
    wall, rib, fillet, hole = s
    return (
        3.0
        + 2.6 * math.exp(-(((wall - 3.6) / 1.1) ** 2))
        + 1.6 * math.exp(-(((rib - 7.5) / 3.2) ** 2))
        + 1.8 * math.exp(-(((rib - 2.3 * wall) / 2.2) ** 2))
        + 1.1 * (1 - math.exp(-fillet / 1.4))
        - 0.12 * max(0.0, fillet - 3.5)
        - 0.035 * (hole - 4.0) ** 2
    )


def scale(s):
    return [(v - lo) / (hi - lo) for v, (_, _, _, lo, hi) in zip(s, SHAPE, strict=True)]


def kernel(a, b):
    return SPREAD**2 * math.exp(-sum((p - q) ** 2 for p, q in zip(a, b, strict=True)) / (2 * LENGTH**2))


def random_shape(rng):
    return tuple(round(rng.uniform(lo, hi), 1) for _, _, _, lo, hi in SHAPE)


class Model:
    """Gaussian process over a fixed set of shapes; each new result costs one row of the Cholesky factor."""

    def __init__(self, shapes):
        self.x = [scale(s) for s in shapes]
        self.v = [[] for _ in self.x]
        self.rows, self.pivots, self.xs, self.w, self.u, self.y = [], [], [], [], [], []
        self.var = [SPREAD**2] * len(self.x)

    def add(self, x, y):
        row = []
        for i, seen in enumerate(self.xs):
            row.append((kernel(x, seen) - sum(a * b for a, b in zip(row, self.rows[i], strict=False))) / self.pivots[i])
        pivot = math.sqrt(SPREAD**2 + NOISE**2 - sum(a * a for a in row))
        for j, cand in enumerate(self.x):
            v = (kernel(cand, x) - sum(a * b for a, b in zip(row, self.v[j], strict=True))) / pivot
            self.v[j].append(v)
            self.var[j] -= v * v
        self.w.append((y - sum(a * b for a, b in zip(row, self.w, strict=True))) / pivot)
        self.u.append((1 - sum(a * b for a, b in zip(row, self.u, strict=True))) / pivot)
        self.rows.append(row)
        self.pivots.append(pivot)
        self.xs.append(x)
        self.y.append(y)

    def predict(self):
        """Mean and standard deviation of the strength of each shape, without the scatter of one break."""
        base = sum(self.y) / len(self.y) if self.y else 0.0
        mean = [
            base + sum(a * (b - base * c) for a, b, c in zip(v, self.w, self.u, strict=True)) for v in self.v
        ]
        return mean, [math.sqrt(max(var, 1e-9)) for var in self.var]


@lru_cache(maxsize=1)
def catalogue():
    rng = random.Random(SEED)
    shapes = [random_shape(rng) for _ in range(CATALOGUE)]
    true = [truth(s) for s in shapes]
    cut = sorted(true, reverse=True)[TOP - 1]
    return shapes, true, frozenset(i for i, t in enumerate(true) if t >= cut)


def measure(i, run=0):
    """The bench result of catalogue bracket i. The same bracket in the same run always reads the same."""
    return catalogue()[1][i] + random.Random(f"{SEED}-{run}-{i}").gauss(0, NOISE)


def start_set(run=0):
    return random.Random(f"{SEED}-start-{run}").sample(range(CATALOGUE), START)


def fitted(tested, run=0):
    shapes = catalogue()[0]
    model = Model(shapes)
    for i in tested:
        model.add(model.x[i], measure(i, run))
    return model


def pick(rule, mean, sd, tested):
    score = {
        "best": lambda i: mean[i],
        "unsure": lambda i: sd[i],
        "balanced": lambda i: mean[i] + KAPPA * sd[i],
    }[rule]
    return max((i for i in range(len(mean)) if i not in tested), key=score)


def campaign(rule, budget, tested, run=0):
    """Let a rule choose `budget` more tests. Returns the brackets in the order it chose them."""
    model, done, chosen = fitted(tested, run), set(tested), []
    for _ in range(budget):
        i = pick(rule, *model.predict(), done)
        model.add(model.x[i], measure(i, run))
        done.add(i)
        chosen.append(i)
    return chosen


@lru_cache(maxsize=1)
def race():
    """Every rule on RUNS repeats: how often a strong bracket is among the first k tests after the start."""
    strong = catalogue()[2]
    out = {}
    for rule in RULES:
        first = []
        for run in range(1, RUNS + 1):
            start = start_set(run)
            if strong & set(start):
                first.append(0)
                continue
            model, done, at = fitted(start, run), set(start), None
            for k in range(1, MAX_BUDGET + 1):
                i = pick(rule, *model.predict(), done)
                if i in strong:
                    at = k
                    break
                model.add(model.x[i], measure(i, run))
                done.add(i)
            first.append(at)
        found = [sum(1 for f in first if f is not None and f <= k) / RUNS for k in range(MAX_BUDGET + 1)]
        half = next((k for k, share in enumerate(found) if share >= 0.5), None)
        out[rule] = {"found": found, "half": half}
    return out


def grid_points(fillet, hole, nx=15, ny=13):
    (_, _, _, wlo, whi), (_, _, _, rlo, rhi) = SHAPE[0], SHAPE[1]
    walls = [wlo + (whi - wlo) * i / (nx - 1) for i in range(nx)]
    ribs = [rlo + (rhi - rlo) * j / (ny - 1) for j in range(ny)]
    return walls, ribs, [(w, r, fillet, hole) for r in ribs for w in walls]


def slice_map(tested, fillet, hole):
    walls, ribs, points = grid_points(fillet, hole)
    model = Model(points)
    for i in tested:
        model.add(scale(catalogue()[0][i]), measure(i))
    mean, sd = model.predict()
    return {"walls": walls, "ribs": ribs, "mean": mean, "sd": sd}


def coverage(tested):
    """Share of untested brackets whose real strength lies inside the model's 95 % band."""
    true = catalogue()[1]
    mean, sd = fitted(tested).predict()
    rest = [i for i in range(CATALOGUE) if i not in tested]
    return sum(abs(true[i] - mean[i]) <= 1.96 * sd[i] for i in rest) / len(rest)


# The leak check: past tests in which each print batch holds near-copies of one design.
BATCHES, FRESH_BATCHES, PER_BATCH, SPLITS = 30, 30, 6, 20
BATCH_SHIFT = 0.5  # kN, what one print run adds or takes from all of its brackets
JITTER = 0.03


@lru_cache(maxsize=1)
def batches():
    rng = random.Random(f"{SEED}-batches")
    rows = []
    for batch in range(BATCHES + FRESH_BATCHES):
        centre, shift = random_shape(rng), rng.gauss(0, BATCH_SHIFT)
        for _ in range(PER_BATCH):
            s = tuple(
                min(hi, max(lo, v + rng.gauss(0, JITTER * (hi - lo))))
                for v, (_, _, _, lo, hi) in zip(centre, SHAPE, strict=True)
            )
            rows.append((batch, s, truth(s) + shift + rng.gauss(0, NOISE)))
    return rows


def predict_rows(train, test):
    model = Model([s for _, s, _ in test])
    for _, s, y in train:
        model.add(scale(s), y)
    return [(y, p) for (_, _, y), p in zip(test, model.predict()[0], strict=True)]


def score(pairs):
    avg = sum(y for y, _ in pairs) / len(pairs)
    miss = sum((y - p) ** 2 for y, p in pairs)
    return {
        "r2": 1 - miss / sum((y - avg) ** 2 for y, _ in pairs),
        "error": sum(abs(y - p) for y, p in pairs) / len(pairs),
    }


@lru_cache(maxsize=1)
def leak():
    rows = batches()
    past = [r for r in rows if r[0] < BATCHES]
    fresh = [r for r in rows if r[0] >= BATCHES]
    held = round(len(past) * 0.2)
    pooled = {"random": [], "batch": []}
    shared = 0.0
    for n in range(SPLITS):
        rng = random.Random(f"{SEED}-split-{n}")
        mixed = rng.sample(past, len(past))
        test, train = mixed[:held], mixed[held:]
        seen = {r[0] for r in train}
        shared += sum(r[0] in seen for r in test) / len(test)
        pooled["random"] += predict_rows(train, test)
        out = set(rng.sample(range(BATCHES), round(held / PER_BATCH)))
        pooled["batch"] += predict_rows([r for r in past if r[0] not in out], [r for r in past if r[0] in out])
    return {
        "random": score(pooled["random"]),
        "batch": score(pooled["batch"]),
        "fresh": score(predict_rows(past, fresh)),
        "shared": shared / SPLITS,
        "rows": len(past),
        "batches": BATCHES,
        "fresh_batches": FRESH_BATCHES,
    }


def shape_text(i):
    wall, rib, fillet, hole = catalogue()[0][i]
    return f"wall {wall} mm, rib {rib} mm, corner {fillet} mm, hole {hole} mm"


def note(tested, leak_seen=False):
    """A research note built only from what this visitor has run."""
    true, strong = catalogue()[1], catalogue()[2]
    model = fitted(tested)
    mean, sd = model.predict()
    chosen = tested[START:]
    top = max(tested, key=measure)
    lines = [
        "# Bracket strength: research note (made-up data)",
        "",
        "## What was tried",
        f"- {START} brackets from a first print, then {len(chosen)} more chosen for testing.",
    ]
    lines += [f"- Test {n}: #{i} ({shape_text(i)}): {measure(i):.2f} kN" for n, i in enumerate(chosen, 1)]
    lines += [
        "",
        "## What is known",
        f"- Strongest so far: #{top} ({shape_text(top)}) at {measure(top):.2f} kN on the bench.",
        f"- {'At least one' if strong & set(tested) else 'None'} of the tested brackets is in the true top {TOP} of {CATALOGUE} (known only because the data is made up).",
        f"- The model's 95 % band holds the true strength for {coverage(tested):.0%} of the {CATALOGUE - len(tested)} untested brackets (made-up truth).",
    ]
    r = race()
    lines.append(
        f"- Over {RUNS} repeated runs, a strong bracket was found within 10 tests in "
        + ", ".join(f"{r[k]['found'][10]:.0%} ({RULE_NAMES[k].lower()})" for k in RULES)
        + "."
    )
    if leak_seen:
        k = leak()
        lines.append(
            f"- Score check: a random split gave R² {k['random']['r2']:.2f}, holding out whole batches {k['batch']['r2']:.2f}, "
            f"new batches {k['fresh']['r2']:.2f}. Report the whole-batch score."
        )
    else:
        lines.append("- Not checked yet: whether a score on these data survives holding out whole print batches.")
    lines += ["", "## What to test next"]
    if len(tested) < CATALOGUE:
        i = pick("balanced", mean, sd, set(tested))
        lines.append(f"- #{i} ({shape_text(i)}): expected {mean[i]:.2f} kN, give or take {1.96 * sd[i]:.2f}.")
        j = pick("unsure", mean, sd, set(tested))
        if j != i:
            lines.append(f"- To learn the most instead: #{j} ({shape_text(j)}), give or take {1.96 * sd[j]:.2f}.")
    lines += ["", "## Limits", "- Four shape measures only; one load direction; the data is invented."]
    return "\n".join(lines)
