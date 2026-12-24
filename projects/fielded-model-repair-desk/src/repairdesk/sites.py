"""Six invented feeds that share one vessel model, and the reader's own seventh."""
from collections import OrderedDict
from dataclasses import dataclass, replace
from functools import lru_cache
from threading import RLock

import numpy as np

from . import rules
from .bench import Base, attempt, build, by_class, chip_features, water_level
from .chips import CLASSES, HOME, HOME_MIX, Conditions, draw

BATCH = 1500
PROOF, TEACH, MAX_ROUNDS = 120, 40, 4
ALPHA = rules.FAMILY_ALPHA / (len(rules.REPAIRS) * MAX_ROUNDS)


@dataclass(frozen=True)
class Site:
    key: str
    name: str
    camera: str
    seed: int
    now: Conditions
    later: Conditions
    later_text: str


SITES = {s.key: s for s in [
    Site("marrow", "Marrow Light", "Mast camera, dusk pass", 101, Conditions(offset=-0.08), Conditions(offset=-0.08),
         "The dusk pass goes on as before."),
    Site("kettle", "Kettle Narrows", "Aircraft pod, unit swapped", 102, Conditions(gain=0.55), HOME,
         "The camera crew recalibrated the pod. Pictures look the way they did before the swap."),
    Site("sable", "Sable Bank", "Mast camera", 103, Conditions(mix=(0.04, 0.03, 0.85, 0.08)), HOME,
         "The fishing season closed. Traffic is back to its usual mix."),
    Site("fallow", "Fallow Sound", "Shore camera", 104, Conditions(gain=0.4, offset=0.3, noise=0.05, blur=1), HOME,
         "The fog lifted."),
    Site("dunn", "Cape Dunn", "Aircraft pod", 125, Conditions(mix=(0.56, 0.07, 0.08, 0.29), refit=0.5),
         Conditions(mix=(0.60, 0.08, 0.06, 0.26), refit=0.6),
         "More cargo vessels with covered decks arrived."),
    Site("gull", "Gull Point", "Shore camera", 106, HOME, HOME, "Nothing changed."),
]}

lock = RLock()
_batches: OrderedDict = OrderedDict()


def own_site(now: Conditions, fades: bool) -> Site:
    return Site("own", "Your own feed", "Conditions set by you", 107, now, HOME if fades else now,
                "The cause went away." if fades else "Conditions stay as you set them.")


@lru_cache(maxsize=1)
def base() -> Base:
    x, y = draw(3000, 1)
    held_x, held_y = draw(800, 2)
    return Base(x, y, held_x, held_y, CLASSES, chip_features, water_level)


def batch(c: Conditions, seed: int) -> tuple[np.ndarray, np.ndarray]:
    key = (c, seed)
    if key not in _batches:
        _batches[key] = draw(BATCH, seed, c)
        while len(_batches) > 4:
            _batches.popitem(last=False)
    return _batches[key]


def label_plan(seed: int, rounds: int) -> tuple[np.ndarray, np.ndarray]:
    """Random chips for the reader, split before anyone looks. Later rounds add to earlier ones."""
    order = np.random.default_rng(seed + 5000).permutation(BATCH)[: rounds * (PROOF + TEACH)]
    blocks = order.reshape(rounds, PROOF + TEACH)
    return blocks[:, :PROOF].ravel(), blocks[:, PROOF:].ravel()


def monitor(b: Base, x: np.ndarray) -> dict:
    """What a drift monitor sees without labels."""
    p, p_home = b.probabilities(x), b.probabilities(b.held_x)
    k = p.shape[1]
    index = {
        "brightness": rules.psi(b.held_x.mean((1, 2)), x.mean((1, 2))),
        "contrast": rules.psi(b.held_x.std((1, 2)), x.std((1, 2))),
        "answers": rules.psi_shares(np.bincount(p_home.argmax(1), minlength=k) / len(p_home),
                                    np.bincount(p.argmax(1), minlength=k) / len(p)),
    }
    loudest = max(index, key=index.get)
    return {"index": {name: round(v, 2) for name, v in index.items()}, "loudest": loudest,
            "drift": round(index[loudest], 2), "alarm": alarm(index[loudest]), "confidence": float(p.max(1).mean())}


def alarm(index: float) -> str:
    return "loud" if index >= 0.25 else "raised" if index >= 0.1 else "quiet"


@lru_cache(maxsize=24)
def look(site: Site, floor: float, home_tol: float) -> dict:
    """One line of the board: the monitor beside the first round of labels."""
    with lock:
        b = base()
        x, y = batch(site.now, site.seed)
        proof, teach = label_plan(site.seed, 1)
        j = rules.judge(attempt(b, "leave", x, y, proof, teach)[0], floor, home_tol, ALPHA)
        return {"key": site.key, "name": site.name, "camera": site.camera, "monitor": monitor(b, x), "now": as_dict(j)}


def as_dict(j: rules.Judged) -> dict:
    s = j.score
    return {"repair": j.repair, **rules.REPAIRS[j.repair], "status": j.status, "why": j.why, "right": s.right, "n": s.n,
            "low": j.low, "high": j.high, "home_loss": s.home_loss, "still_learning": s.rising,
            "classes": [{"name": k, "right": r, "n": n} for k, (r, n) in s.classes.items()]}


@lru_cache(maxsize=24)
def attempts(site: Site, rounds: int) -> tuple[list[rules.Score], dict[str, np.ndarray]]:
    """The costly part, kept apart from the judging: a new floor needs no new training."""
    x, y = batch(site.now, site.seed)
    proof, teach = label_plan(site.seed, rounds)
    done = {repair: attempt(base(), repair, x, y, proof, teach) for repair in rules.REPAIRS}
    return [score for score, _ in done.values()], {k: said for k, (_, said) in done.items() if said is not None}


def bake_off(site: Site, rounds: int, floor: float, home_tol: float) -> dict:
    with lock:
        x, y = batch(site.now, site.seed)
        proof, teach = label_plan(site.seed, rounds)
        scores, said = attempts(site, rounds)
        judged = [rules.judge(s, floor, home_tol, ALPHA) for s in scores]
        decision = rules.decide(judged, floor, ALPHA, rounds, MAX_ROUNDS, PROOF, home_tol)
        shown = decision.repair or "leave"
        wrong = [int(i) for i in proof if said["leave"][i] != y[i]][:12]
        return {
            "site": site.name, "rounds": rounds, "max_rounds": MAX_ROUNDS,
            "labels": {"proof": len(proof), "teach": len(teach), "next_round": PROOF + TEACH},
            "repairs": [as_dict(j) for j in judged],
            "decision": vars(decision),
            "misses": [{"chip": pixels(x[i]), "truth": CLASSES[y[i]], "said": CLASSES[said["leave"][i]],
                        "after": CLASSES[said[shown][i]]} for i in wrong],
            "after_repair": decision.repair,
        }


def pictures(site: Site) -> dict:
    """Six home chips next to six from the field, the field ones being the first teaching chips."""
    with lock:
        b = base()
        x, y = batch(site.now, site.seed)
        _, teach = label_plan(site.seed, 1)
        said = b.answers(x)
        home = [int(np.flatnonzero(b.held_y == c)[k]) for k in (0, 1) for c in range(3)]
        return {"home": [{"chip": pixels(b.held_x[i]), "truth": CLASSES[b.held_y[i]]} for i in home],
                "field": [{"chip": pixels(x[i]), "truth": CLASSES[y[i]], "said": CLASSES[said[i]]} for i in teach[:6]]}


def pixels(chip: np.ndarray) -> list[int]:
    return np.round(chip * 255).astype(int).ravel().tolist()


def next_batch(site: Site, repair: str | None, rounds: int, floor: float) -> dict:
    """Ship (or pull), draw next week's batch, label 120 new chips, and act on what they show."""
    with lock:
        b = base()
        x, y = batch(site.now, site.seed)
        _, teach = label_plan(site.seed, rounds)
        later_x, later_y = batch(site.later, site.seed + 1000)
        proof = np.random.default_rng(site.seed + 6000).permutation(BATCH)[:PROOF]

        def score(name):
            run, problem = build(b, name, x[teach], y[teach])
            if run is None:
                raise ValueError(problem)
            said = run(later_x)[proof]
            right = int((said == later_y[proof]).sum())
            low, high = rules.bounds(right, PROOF, rules.FAMILY_ALPHA)
            return {"repair": name, "name": rules.REPAIRS[name]["name"], "right": right, "n": PROOF, "low": low,
                    "high": high, "state": rules.watch(right, PROOF, floor),
                    "classes": [{"name": k, "right": r, "n": n}
                                for k, (r, n) in by_class(said, later_y[proof], CLASSES).items()]}

        original = score("leave")
        shipped = score(repair) if repair else None
        outcome, text = react(shipped, original)
        return {"what_changed": site.later_text, "shipped": shipped, "original": original, "outcome": outcome,
                "text": text}


def react(shipped: dict | None, original: dict) -> tuple[str, str]:
    good = original["state"] == "held"
    if shipped is None:
        return ("restored", "The model ran in shadow and is back above the floor. It goes back into service.") if good \
            else ("off", "The model ran in shadow and is still not proven. People keep reading this feed.")
    if shipped["state"] == "held":
        return "held", f"{shipped['name']} holds on the new batch. It stays in service."
    if shipped["state"] == "unclear":
        return "unclear", f"{shipped['name']} is not proven on the new batch. It stays, and the next batch gets labels too."
    if shipped["repair"] == "leave":
        return "off", "The model is proven to be under the floor. It is taken off this feed and people read it."
    if good:
        return "rolled_back", (f"{shipped['name']} is proven to be under the floor. It was rolled back. "
                               "The original model passes on the same labels and is in service again.")
    return "rolled_back_off", (f"{shipped['name']} is proven to be under the floor. It was rolled back. "
                               "The original model does not pass either, so people read this feed.")


def with_mix(now: Conditions, mix: list[float]) -> Conditions:
    return replace(now, mix=tuple(mix) if sum(mix) > 0 else HOME_MIX)
