"""Find one rule per case type from train rows. This module is only ever handed the train file."""
import numpy as np
from sklearn.tree import DecisionTreeClassifier

from . import criteria

DEPTH, MIN_LEAF = 3, 25
ANSWERS = {"y": "yes", "n": "no"}


def answers_for(case: dict, crit: list[dict], model_answers: dict | None) -> str | None:
    if model_answers is None:
        return criteria.answer_keywords(case, crit)
    row = model_answers.get(case["id"])
    if not row or row["f"] != criteria.facts_hash(case["facts"]) or len(row["v"]) != len(crit):
        return None
    return row["v"]


def features(case: dict, crit: list[dict], answers: str) -> set[str]:
    """The conditions that are true of a case, as 'name=value' strings."""
    out = {f"{c['key']}={ANSWERS[a]}" for c, a in zip(crit, answers, strict=True) if a in ANSWERS}
    return out | {f"@{k}={v}" for k, v in case["attrs"].items() if v}


def fit(train: list[dict], crit: list[dict], model_answers: dict | None, target: float) -> dict:
    """A shallow tree. A leaf approves alone only when its train approval share reaches the target."""
    rows = [(c, a) for c in train if c["has_facts"] and (a := answers_for(c, crit, model_answers)) is not None]
    rule = {"paths": [], "train_n": len(rows), "train_approved": sum(c["approve"] for c, _ in rows)}
    if len(rows) < 2 * MIN_LEAF:
        return rule
    sets = [features(c, crit, a) for c, a in rows]
    names = sorted({f for s in sets for f in s})
    if not names:
        if rule["train_approved"] >= target * len(rows):
            rule["paths"].append({"when": [], "train_n": len(rows), "train_approved": rule["train_approved"]})
        return rule
    x = np.array([[f in s for f in names] for s in sets], dtype=np.int8)
    y = np.array([c["approve"] for c, _ in rows])
    tree = DecisionTreeClassifier(max_depth=DEPTH, min_samples_leaf=MIN_LEAF, criterion="entropy", random_state=0).fit(x, y).tree_

    def walk(node: int, path: list):
        if tree.children_left[node] < 0:
            share = tree.value[node][0]
            n = int(tree.n_node_samples[node])
            p = float(share[1] / share.sum()) if len(share) > 1 else float(y[0])
            if p >= target:
                rule["paths"].append({"when": path, "train_n": n, "train_approved": round(p * n)})
            return
        name = names[tree.feature[node]]
        walk(tree.children_left[node], [*path, {"condition": name, "holds": False}])
        walk(tree.children_right[node], [*path, {"condition": name, "holds": True}])

    walk(0, [])
    rule["paths"] = simplify(rule["paths"])
    return rule


def simplify(paths: list[dict]) -> list[dict]:
    """The same rule in fewer words: it is true of exactly the same cases.

    Two paths that differ only in one condition's answer become one without it. A path that contains another
    path's conditions, apart from one it states the opposite way, drops that one."""
    def key(p):
        return {(c["condition"], c["holds"]) for c in p["when"]}

    paths = [dict(p, when=list(p["when"])) for p in paths]
    changed = True
    while changed:
        changed = False
        for a in paths:
            for b in paths:
                if a is b or changed:
                    continue
                only_a, only_b = key(a) - key(b), key(b) - key(a)
                if len(only_a) != 1 or next(iter(only_a))[0] not in {n for n, _ in only_b}:
                    continue
                name, holds = next(iter(only_a))
                if (name, not holds) not in only_b:
                    continue
                if len(only_b) == 1:
                    a["when"] = [c for c in a["when"] if c["condition"] != name]
                    a["train_n"] += b["train_n"]
                    a["train_approved"] += b["train_approved"]
                    paths = [p for p in paths if p is not b]
                else:
                    b["when"] = [c for c in b["when"] if c["condition"] != name]
                changed = True
    return paths


def matches(path: list[dict], have: set[str]) -> bool:
    return all((c["condition"] in have) == c["holds"] for c in path)


def approves(rule: dict, have: set[str]) -> bool:
    return any(matches(p["when"], have) for p in rule["paths"])


def describe(condition: dict, crit: list[dict]) -> str:
    name, value = condition["condition"].rsplit("=", 1)
    if name.startswith("@"):
        verb = "is" if condition["holds"] else "is not"
        return f"{name[1:]} {verb} {value}"
    by_key = {c["key"]: c for c in crit}
    c = by_key.get(name, {})
    if "term" in c:
        return f"the facts {'mention' if (value == 'yes') == condition['holds'] else 'do not mention'} \"{c['term'].replace('_', ' ')}\""
    q = c.get("question", name)
    other = {"yes": "NO", "no": "YES"}.get(value, "")
    return f"{q} {value.upper()}" if condition["holds"] else f"{q} {other} or not stated"
