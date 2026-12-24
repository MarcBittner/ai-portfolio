"""Runs repairs on a copy of the pipeline rebuilt from the log, and reads every screen again afterwards."""
from .log import Line, clock
from .pipeline import TABLES, Pipeline
from .trace import STATUS_WORDS, by_home, trace_home


class RepairError(ValueError):
    pass


def _check(lines: list[Line], home: str) -> dict:
    rows = by_home(lines).get(home)
    if not rows:
        raise RepairError(f"{home[:64]} is not in this log")
    return trace_home(home, rows, max(x.t for x in lines), 0)


def _result(before: dict, after: dict, name: str) -> str:
    wrong = [s for s in after["surfaces"] if s["state"] == "wrong"]
    if after["verdict"] == "right":
        return f"{name}. All three screens were read again and show version {after['truth']['ver']}."
    labels = " and ".join(s["label"].lower() for s in wrong)
    store = next(s for s in after["surfaces"] if s["id"] == "dashboard")
    if store["state"] == "wrong":
        return (f"{name}. Still wrong: the listing store itself holds version {store['ver']} "
                f"({STATUS_WORDS[store['status']]}), so every copy made from it is wrong too. Repair the store first.")
    return f"{name}. Still wrong: {labels}."


def apply_actions(lines: list[Line], actions: list[dict]) -> tuple[list[Line], list[dict]]:
    """Returns the log with the lines the actions added, and one result per action."""
    lines = list(lines)
    results = []
    if not actions:
        return lines, results
    p = Pipeline.restore(lines)
    now = lines[-1].t if lines else 0
    number = max((x.no for x in lines), default=0)
    fixes = 0

    def commit():
        nonlocal number
        for x in p.lines:
            number += 1
            x.no = number
            lines.append(x)
        p.lines = []

    def step(kind: str, home: str, seen: dict) -> None:
        nonlocal now, fixes
        now, fixes = now + 1000, fixes + 1
        msg, truth = f"fix-{fixes}", seen["truth"]
        if kind == "refetch":
            if seen["verdict"] == "conflict":
                raise RepairError(f"{home}: the feed sent two different contents for version {truth['ver']}, ask the feed")
            if truth["status"] is None:
                raise RepairError(f"{home}: this log does not say what version {truth['ver']} contains")
            p.write("store.write", now, home, (truth["ver"], truth["status"], truth["price"]), msg)
        elif kind == "reindex":
            row = p.row(TABLES["store.write"], home)
            if row is None:
                raise RepairError(f"{home}: this log does not say what the listing store holds")
            p.write("index.write", now, home, row, msg)
        else:
            row = p.row(TABLES["store.write"], home)
            p.evict(now, home, row[0] if row else 0, msg)

    for action in actions:
        kind = action["type"]
        first = len(lines)
        if kind == "repair":
            homes = list(dict.fromkeys(action["homes"]))
            repaired, after = 0, None
            for home in homes:
                before = _check(lines, home)
                if before["verdict"] == "conflict":
                    step("refetch", home, before)
                for s in before["plan"]:
                    step(s["type"], home, before)
                commit()
                after = _check(lines, home)
                repaired += bool(before["plan"]) and after["verdict"] == "right"
                if after["verdict"] != "right":
                    raise RepairError(f"{home} is still wrong after its plan")
            message = (f"{repaired} {'home' if repaired == 1 else 'homes'} repaired. All three screens were read again "
                       "and show the newest version." if repaired else "Nothing to repair: every screen is right.")
            results.append({"message": message, "fixed": True, "from_line": first, "home": homes[0]})
            continue
        home = action["home"]
        before = _check(lines, home)
        if kind == "redeliver":
            truth = before["truth"]["ver"]
            old = next((x for x in reversed(lines) if x.home == home and x.kind == "feed.received" and x.ver < truth), None)
            if old is None:
                raise RepairError(f"{home}: there is no older message to send again")
            now += 1000
            value = (old.ver, old.status, old.price)
            p.emit(now, "feed.received", home, *value, old.msg)
            written = p.write("store.write", now + 100, home, value, old.msg, guard=action["guard"])
            if written:
                p.write("index.write", now + 200, home, value, old.msg, guard=action["guard"])
                p.evict(now + 200, home, old.ver, old.msg)
                now += 200
            else:
                now += 100
            commit()
            after = _check(lines, home)
            name = f"Old message {old.msg} (version {old.ver}) arrived again at {clock(now)}"
            message = (_result(before, after, name + " and was written over the newer version") if written
                       else f"{name} and was refused, because the store already holds a newer version.")
            results.append({"message": message, "fixed": after["verdict"] == "right", "from_line": first, "home": home})
            continue
        step(kind, home, before)
        commit()
        after = _check(lines, home)
        name = {"evict": "Saved page cleared", "reindex": "Search index rewritten from the listing store",
                "refetch": "Listing store rewritten from the feed"}[kind]
        results.append({"message": _result(before, after, name), "fixed": after["verdict"] == "right",
                        "from_line": first, "home": home})
    p.close()
    return lines, results
