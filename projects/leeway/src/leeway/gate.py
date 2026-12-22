"""Score a rule on later cases and decide how much it may do. The only automatic action is approve."""
import math
from statistics import NormalDist

from . import learn

Z = 1.959964
MIN_TEST, MIN_TRAIN = 30, 50
DRIFT_POINTS, DRIFT_P = 0.10, 0.01
APPROVE, ROUTE = "approve", "route_to_person"
# "no_ai": approving every case already passes, so nothing an AI did earned it.
AUTO = ("run_alone", "no_ai")
VALUES = ("yes", "no", "unknown")
APPROVE_ALL = {"paths": [{"when": [], "train_n": 0, "train_approved": 0}]}


def wilson(k: int, n: int, z: float = Z) -> float:
    """Lower end of the Wilson score interval for k successes in n."""
    if n == 0:
        return 0.0
    p = k / n
    z2 = z * z
    return max(0.0, (p + z2 / (2 * n) - z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))) / (1 + z2 / n))


def drifted(k1: int, n1: int, k2: int, n2: int) -> bool:
    if not n1 or not n2:
        return False
    p1, p2 = k1 / n1, k2 / n2
    pooled = (k1 + k2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if abs(p1 - p2) <= DRIFT_POINTS or se == 0:
        return False
    return 2 * (1 - NormalDist().cdf(abs(p1 - p2) / se)) < DRIFT_P


def cases_needed(p: float, target: float) -> int | None:
    """Covered later cases needed before a rule with this precision clears the target."""
    if p <= target:
        return None
    for n in range(1, 20001):
        if wilson(p * n, n) >= target:
            return n
    return None


def viewer(crit: list[dict], answers: dict | None):
    """case -> the conditions true of it, or None when it has no answers."""
    def have(case: dict) -> set[str] | None:
        a = learn.answers_for(case, crit, answers)
        return None if a is None else learn.features(case, crit, a)
    return have


def unconditional(rule: dict) -> bool:
    return any(not p["when"] for p in rule["paths"])


def score(rule: dict, cases: list[dict], have) -> dict:
    """What the rule would have approved among these cases, and which of those the expert denied."""
    covered, errors = [], []
    every = unconditional(rule)
    for c in cases:
        if not every:
            true = have(c) if c["has_facts"] else None
            if true is None or not learn.approves(rule, true):
                continue
        covered.append(c["id"])
        if not c["approve"]:
            errors.append(c["id"])
    n, k = len(covered), len(covered) - len(errors)
    return {"covered": n, "right": k, "errors": errors, "precision": k / n if n else None, "floor": wilson(k, n), "covered_ids": covered}


def judge(rule: dict, test: list[dict], have, target: float, strict: float,
          train_rate: tuple[int, int] | None, check_drift: bool = True,
          offer_every: bool = True) -> dict:
    scoped = [c for c in test if c["has_facts"]]
    yes, n = sum(c["approve"] for c in scoped), len(scoped)
    base = yes / n if n else 0.0
    all_yes, all_n = sum(c["approve"] for c in test), len(test)
    all_floor = wilson(all_yes, all_n)
    s = score(rule, test, have)
    out = {**s, "target": target, "later_cases": len(test), "later_with_facts": n, "approve_all": {"precision": base, "floor": wilson(yes, n), "n": n, "errors": n - yes},
           "approve_every": {"precision": all_yes / all_n if all_n else 0.0, "floor": all_floor, "n": all_n, "errors": all_n - all_yes},
           "coverage": s["covered"] / len(test) if test else 0.0, "approve_every_case": False, "more_cases": None, "passes_strict": False, "left_out": None}

    def verdict(v, why):
        out["verdict"], out["why"] = v, why
        return out

    if train_rate is not None and train_rate[1] < MIN_TRAIN:
        out["more_cases"] = MIN_TRAIN - train_rate[1]
        return verdict("no_data", f"Only {train_rate[1]} earlier cases with facts. At least {MIN_TRAIN} are needed to find a rule.")
    if n < MIN_TEST:
        out["more_cases"] = max(MIN_TEST, cases_needed(1.0, target) or MIN_TEST) - n
        return verdict("no_data", f"Only {n} later cases with facts to test on. At least {MIN_TEST} are needed.")
    if check_drift and train_rate is not None and drifted(train_rate[0], train_rate[1], yes, n):
        return verdict("do_not", f"The experts changed: they approved {train_rate[0] / train_rate[1]:.0%} of these before and {base:.0%} later.")
    if all_floor >= target and (offer_every or unconditional(rule)):
        ids, errors = [c["id"] for c in test], [c["id"] for c in test if not c["approve"]]
        out.update(covered=all_n, right=all_yes, errors=errors, covered_ids=ids, precision=all_yes / all_n, floor=all_floor,
                   approve_every_case=True, coverage=1.0, passes_strict=all_floor >= strict)
        return verdict("no_ai", f"Experts approved {all_yes} of {all_n} later cases, so review adds little here. Floor {all_floor:.3f} against {target:.2f}. No rule or model is involved.")
    if unconditional(rule):
        return verdict("do_not", f"Approving every case is right {all_yes / all_n:.0%} of the time, floor {all_floor:.3f}, under {target:.2f}.")
    if not s["covered"]:
        return verdict("do_not", "No group of earlier cases was approved often enough to make a rule.")
    if s["precision"] <= base:
        return verdict("do_not", f"The rule is right {s['precision']:.0%} of the time. Approving everything is right {base:.0%}. It adds nothing.")
    out["passes_strict"] = s["floor"] >= strict and s["floor"] > base
    taken = set(s["covered_ids"])
    rest = [c for c in scoped if c["id"] not in taken]
    if rest:
        out["left_out"] = {"n": len(rest), "approved": sum(c["approve"] for c in rest)}
    if s["floor"] >= target and s["floor"] > base:
        return verdict("run_alone", f"Floor {s['floor']:.3f} clears {target:.2f} and beats approving everything ({base:.3f}).")
    need = cases_needed(s["precision"], max(target, base))
    out["more_cases"] = None if need is None else max(0, need - s["covered"])
    if s["floor"] >= target:
        why = f"Approving all {n} cases with facts is right {base:.1%}. This rule's floor is {s['floor']:.1%}, so we cannot yet show it is better."
        if rest:
            a = out["left_out"]["approved"]
            why += f" The {len(rest)} cases it leaves out were approved {a} times ({a / len(rest):.1%}), against {s['precision']:.1%} for the ones it takes."
        return verdict("suggest", why)
    return verdict("suggest", f"More often right than approving everything ({s['precision']:.0%} against {base:.0%}), but the floor is {s['floor']:.3f}, under {target:.2f}.")


def check_case(mapping: dict, case_type: str, answers: dict[str, str], attrs: dict[str, str]) -> dict:
    """What an agent may do with one new case. It can return approve or route_to_person, nothing else.

    Scoring reads an absent answer as "NO or not stated". A live case does not: anything missing,
    unknown or misspelled goes to a person."""
    def route(why, missing=()):
        return {"action": ROUTE, "why": why, "missing": list(missing), "matched": []}

    t = next((t for t in mapping["types"] if t["type"] == case_type), None)
    if t is None:
        return route("This case type is not in the map.")
    if t["verdict"] not in AUTO:
        return route(f"This case type has not earned running alone: {t['why']}")
    keys = {c["key"] for c in t["criteria"]}
    names = set(mapping.get("attributes") or ())
    unknown = sorted([k for k in answers if k not in keys] + [f"attribute {k}" for k in attrs if k not in names])
    if unknown:
        return route(f"Not a question or attribute of this case type: {', '.join(unknown)[:300]}.")
    bad = sorted(k for k, v in answers.items() if str(v).lower() not in VALUES)
    if bad:
        return route(f"An answer must be yes, no or unknown. Check: {', '.join(bad)}.")
    if t["approve_every_case"]:
        return {"action": APPROVE, "why": f"This kind is approved without a rule. {t['why']}", "missing": [], "matched": []}
    used = {c["condition"].rsplit("=", 1)[0] for p in t["rule"]["paths"] for c in p["when"]}
    missing = sorted(k for k in used if (not attrs.get(k[1:]) if k.startswith("@") else str(answers.get(k, "")).lower() not in ("yes", "no")))
    if missing:
        return route("The rule needs a yes or no for every question it uses. Missing or unknown: " + ", ".join(missing) + ".", missing)
    have = {f"{k}={str(v).lower()}" for k, v in answers.items() if str(v).lower() in ("yes", "no")}
    have |= {f"@{k}={v}" for k, v in attrs.items() if v}
    for p in t["rule"]["paths"]:
        if learn.matches(p["when"], have):
            return {"action": APPROVE, "why": "Matches the tested rule.", "missing": [], "matched": [learn.describe(c, t["criteria"]) for c in p["when"]]}
    return route("The case does not match the tested rule.")
