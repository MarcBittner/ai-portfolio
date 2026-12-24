"""Random firms, compared with a second, deliberately plain reading of the rules."""
import random

import pytest
from firm import FILES

from wallgate.access import View
from wallgate.bundle import dump, parse
from wallgate.fixes import apply, plan, score
from wallgate.repro import shrink


def random_firm(seed: int) -> dict:
    r = random.Random(seed)
    people = [f"p{i}" for i in range(6)]
    groups = [f"G{i}" for i in range(5)]
    members = {(g, f"u:{p}") for g in groups for p in people if r.random() < .25}
    members |= {(a, f"g:{b}") for a in groups for b in groups if a != b and r.random() < .15}
    members |= {(g, "u:p0") for g in groups}

    def who():
        return r.choice([f"u:{r.choice(people)}", f"g:{r.choice(groups)}"])

    def entries():
        return "; ".join(f"{who()}={r.choice(['read', 'full', 'none'])}" for _ in range(r.randint(0, 3)))

    objects, docs = [], []
    for w in range(3):
        objects.append(f"WS-{w},workspace,,w,{r.choice(['public', 'private'])},{entries()}")
        for d in range(3):
            docs.append(f"D-{w}{d}")
            own = r.random() < .3
            objects.append(f"D-{w}{d},document,WS-{w},d,{r.choice(['public', 'private']) if own else 'inherit'},"
                           f"{entries() if own else ''}")
    walls = [f"W-{w},WS-{w},{r.choice(['exclude', 'only'])},{who()}; {who()},2026-01-01T00:00:00Z"
             for w in range(3) if r.random() < .6]

    def table(name, rows):
        return FILES[name].splitlines()[0] + "\n" + "".join(x + "\n" for x in rows)

    return {
        **FILES,
        "users.csv": table("users.csv", [f"{p},{p},e{p},{p}@f.example,active" for p in people] + ["svc,s,,,active"]),
        "groups.csv": table("groups.csv", [f"{g},{m}" for g, m in sorted(members)]),
        "security.csv": table("security.csv", objects),
        "walls.csv": table("walls.csv", walls),
        "directory.csv": table("directory.csv", [f"e{p},{p}@f.example,active,{r.choice(['yes'] * 5 + ['no'])}"
                                                 for p in people]),
        "accounts.csv": table("accounts.csv", [f"{p}@f.example,{r.choice([p] * 6 + ['', 'p0'])},active"
                                               for p in people]),
        "index.csv": table("index.csv", [
            f"{d},ready,{r.choice(['public', 'private'])},{entries()},{who() if r.random() < .3 else ''},,"
            "2026-02-01T00:00:00Z" for d in docs if r.random() < .8]),
        "library_groups.csv": table("library_groups.csv", {f"{g},{p}" for g in groups for p in people
                                                           if r.random() < .3}),
        "connector.json": FILES["connector.json"].replace('["WS-1", "WS-2"]', '["WS-0", "WS-1", "WS-2"]').replace(
            '"expand_nested_groups": true', f'"expand_nested_groups": {r.choice(["true", "false"])}'),
    }


def may_open(b, who: str, doc: str) -> bool:
    """Plain reading: no memo, no shared code with the app."""
    def member(kind, name, trail=()):
        if kind == "u":
            return name == who
        return name not in trail and any(member(k, n, (*trail, name)) for k, n in b.groups.get(name, ()))

    o = b.objects[doc]
    ws = b.objects[o.parent]
    for w in b.walls:
        if w.workspace == ws.id:
            listed = any(member(*m) for m in w.members)
            if listed == (w.kind == "exclude"):
                return False
    holder = ws if o.default == "inherit" else o
    own = [lv for k, n, lv in holder.entries if k == "u" and n == who]
    if own:
        return own[0] != "none"
    levels = [lv for k, n, lv in holder.entries if k == "g" and member(k, n)]
    return False if "none" in levels else True if levels else holder.default == "public"


@pytest.mark.parametrize("seed", range(150))
def test_random_firms(seed):
    b = parse(random_firm(seed))
    v = View(b)
    for p in v.people:
        for d in v.documents:
            assert v.allowed(p, d) == may_open(b, p, d), (p, d)
    assert parse(dump(b)).connector == b.connector
    steps = plan(b, 4)
    if steps:
        assert steps[-1]["breach"] <= score(b)[0]
    for f in v.findings()[:2]:
        shrink(b, f.person, f.docs[0])  # Raises when the small case answers differently.
    clean = b
    for fix in ("expand_groups", "rematch", "fix_sso", "provision", "permission_sync", "read_missing",
                *(f"admit_service:WS-{w}" for w in range(3))):
        clean = apply(clean, fix)
    assert score(clean)[0] == 0, View(clean).findings()
