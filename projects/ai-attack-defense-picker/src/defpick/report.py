"""One run as plain facts and sentences. The screen and the board page both read this and nothing else."""

from functools import lru_cache

import numpy as np

from defpick import model
from defpick.engine import Engine

# A threat is open when the plan takes away less than half of what it costs today.
OPEN_SHARE = 0.5
TEST_SIZES = (20, 40, 60, 100, 200, 300)
OUTCOMES = 20
WORDS = ("No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven")


def money(value: float) -> str:
    return f"{value:.1f}"


def amount(value: float) -> str:
    return "less than 0.1 million" if value < 0.05 else f"{money(value)} million"


def count(n: int) -> str:
    return WORDS[n].lower() if n < len(WORDS) else str(n)


def join(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


@lru_cache(maxsize=4)
def engine(quarter: str) -> Engine:
    return Engine(model.load(quarter))


def in_order(e: Engine, chosen: set[str], first: str | None) -> list[str]:
    """Largest drop first, given what is already listed; a needed item comes before the one that needs it."""
    listed: list[str] = []
    if first:
        listed = sorted(e.with_needed(first), key=lambda n: n == first)
    while set(listed) != chosen:
        ready = [n for n in sorted(chosen - set(listed)) if e.item[n].get("needs") in (None, *listed)]
        listed.append(min(ready, key=lambda n: e.loss(set(listed) | e.with_needed(n))))
    return listed


def without(e: Engine, chosen: set[str], names: set[str]) -> set[str]:
    """Take items out, and with them whatever needs them."""
    left = chosen - names
    return {n for n in left if e.item[n].get("needs") in (None, *left)}


def lowers(e: Engine, chosen: set[str], name: str) -> list[str]:
    rest = without(e, chosen, {name})
    gains = []
    for threat in e.threats:
        gain = e.threat_loss(threat, rest) - e.threat_loss(threat, chosen)
        if gain > 0.005:
            gains.append((gain, threat))
    return [e.threats[t]["short"] for _, t in sorted(gains, reverse=True)]


def threat_rows(e: Engine, chosen: set[str]) -> list[dict]:
    rows = []
    for key, threat in e.threats.items():
        row = {"id": key, "tag": threat["tag"], "name": threat["name"], "short": threat["short"], "trade": threat["trade"],
               "group": threat["group"], "carrier": threat["carrier"]}
        for label, plan in (("today", set()), ("after", chosen)):
            draws = e.threat_draws(key, plan)
            row[label] = {"mean": round(float(draws.mean()), 3),
                          "low": round(float(np.percentile(draws, 5)), 3),
                          "high": round(float(np.percentile(draws, 95)), 3)}
        row["open"] = e.threat_loss(key, chosen) > (1 - OPEN_SHARE) * e.threat_loss(key, set())
        rows.append(row)
    return rows


# the visitor's change ------------------------------------------------------

def main_threat(e: Engine, name: str) -> str:
    return max((x["threat"] for x in e.item[name]["effects"]), key=lambda t: e.threat_loss(t, set()))


def price_line(e: Engine, free: set[str], forced: set[str], first: str) -> str:
    item = e.item[first]
    if first in free:
        return f"“{item['short']}” is in the plan anyway, so putting it first changes nothing."
    gain = e.loss(without(e, forced, {first})) - e.loss(forced)
    pushed = free - forced
    lost = e.loss(without(e, free, pushed)) - e.loss(free)
    text = f"Putting “{item['short']}” first takes {item['weeks']} weeks, lowers expected loss by {amount(gain)}"
    if pushed:
        what = "one item" if len(pushed) == 1 else f"{count(len(pushed))} items"
        names = join([lower_first(e.item[n]["short"]) for n in sorted(pushed)])
        text += f" and pushes out {what} that would have lowered it by {amount(lost)} ({names})"
    added = forced - free - e.with_needed(first)
    if added:
        text += f". The weeks left over go to {join([lower_first(e.item[n]['short']) for n in sorted(added)])}"
    return text + f". In all, {money(e.loss(forced) - e.loss(free))} million more is left open each year."


def reason_line(e: Engine, forced: set[str], first: str) -> str:
    item, threat = e.item[first], main_threat(e, first)
    rest = without(e, forced, {first})
    others = [n for n in rest if any(x["threat"] == threat for x in e.item[n]["effects"])]
    label = e.threats[threat]["short"].lower()
    if not others:
        return f"Nothing else in this plan acts on “{label}”; the price is the weeks it takes from other work."
    left = round(100 * float(e.through(threat, rest).mean()))
    names = join([lower_first(e.item[n]["short"]) for n in sorted(others)])
    lead = "only " if left < 50 else ""
    return (f"With {names} in the plan, {lead}{left} of 100 attempts at “{label}” still get through. "
            f"{item['short']} can only work on those.")


def would_be_worth(e: Engine, free: set[str], first: str) -> str:
    """Worsen the defense it leans on until the item enters the best plan; failing that, make the threat commoner."""
    item, threat = e.item[first], main_threat(e, first)
    leans = [(float(e.share(owner, x).mean()), owner, x) for owner, x in e.effects(threat, free)
             if owner in free and "stops" in x]
    tried = ""
    if leans:
        _, owner, effect = max(leans, key=lambda row: row[0])
        miss = 1 - e.share(owner, effect)
        words = e.item[owner]["miss"]
        now = round(100 * float(miss.mean()))
        for share in range(now + 1, 101):
            shares = 1 - np.clip(miss * (share / 100) / miss.mean(), 0, 1)
            other = Engine(e.data, {e.key(owner, effect): shares}, e._cache)
            if first in other.best():
                return (f"It would come into the plan if {words.format(n=share - 1)}. "
                        f"The figure behind the plan today is about {now} of 100.")
        tried = f"even if {words.format(n=99)}"
    for factor in (1.5, 2, 3, 4, 5, 6, 8, 10, 15, 20):
        data = dict(e.data, threats=[dict(t, per_year=[v * factor for v in t["per_year"]]) if t["id"] == threat else t
                                     for t in e.data["threats"]])
        if first in Engine(data).best():
            start = f"It does not come in {tried}. " if tried else ""
            return (f"{start}It would come into the plan if “{e.threats[threat]['short'].lower()}” were tried "
                    f"{factor:g} times as often as assumed.")
    tried = f" {tried}, nor" if tried else ""
    return f"No value tried brings {lower_first(item['short'])} into the plan:{tried} at 20 times as many attempts."


# close calls ----------------------------------------------------------------

def settling_test(e: Engine, chosen: set[str], rival: set[str]) -> dict | None:
    """Which one figure, tested by us, would most often pull the two plans clearly apart."""
    limit = e.data["close_limit"]
    candidates = [(owner, x) for owner in sorted(chosen ^ rival) for x in e.item[owner]["effects"]]
    best = None
    for tries in TEST_SIZES:
        for owner, effect in candidates:
            key, threat = e.key(owner, effect), effect["threat"]
            now = e.share(owner, effect)
            result = effect.get("stops") or effect["smaller"]
            a, b = (result["tested"][0], result["tested"][1] - result["tested"][0]) if "tested" in result else (0, 0)
            fixed = (e.loss(chosen) - e.threat_loss(threat, chosen)) - (e.loss(rival) - e.threat_loss(threat, rival))
            settled = 0
            for i, outcome in enumerate(np.quantile(now, (np.arange(OUTCOMES) + 0.5) / OUTCOMES)):
                rng = np.random.default_rng([e.data["seed"], tries, i])
                e.replaced[key] = rng.beta(a + outcome * tries + 1, b + (1 - outcome) * tries + 1, e.draws)
                gap = fixed + e.threat_loss(threat, chosen) - e.threat_loss(threat, rival)
                settled += abs(gap) >= limit
                del e.replaced[key]
            if best is None or settled > best["settled"]:
                best = {"item": owner, "threat": threat, "tries": tries, "settled": int(settled)}
        if best and best["settled"] >= 0.8 * OUTCOMES:
            break
    if best is None or not best["settled"]:
        return None
    best["text"] = (f"The test that would settle it best: try “{e.item[best['item']]['short']}” "
                    f"{best['tries']} times against “{e.threats[best['threat']]['short'].lower()}”. In "
                    f"{best['settled']} of {OUTCOMES} possible results the two plans are then clearly apart.")
    return best


# the run -------------------------------------------------------------------

@lru_cache(maxsize=64)
def run(quarter: str = "1", first: str | None = None) -> dict:
    # A private engine: settling_test swaps figures in and out, which a shared one must never see.
    e = Engine(model.load(quarter))
    free = e.best()
    chosen = e.best(first) if first else free
    mine = e.feasible[(e.feasible & e.bit[first]) != 0] if first else e.feasible
    other = mine[((mine & e.mask(chosen)) != e.mask(chosen)) & ((mine | e.mask(chosen)) != e.mask(chosen))]
    rival = e.ids(e.lowest(other)) if len(other) else None
    today, after = e.loss(set()), e.loss(chosen)
    rows = threat_rows(e, chosen)
    open_rows = [r for r in rows if r["open"]]
    order = in_order(e, chosen, first)
    steps = [{"id": n, "name": e.item[n]["name"], "short": e.item[n]["short"], "tag": e.item[n]["tag"], "weeks": e.item[n]["weeks"],
              "type": e.item[n]["type"], "lowers": lowers(e, chosen, n),
              "measure": e.item[n]["measure"].format(n=e.item[n]["target"])} for n in order]
    still, beats = e.still_best(chosen, rival)
    gap = e.loss(rival) - after if rival is not None else None
    close = gap is not None and abs(gap) < e.data["close_limit"]
    opened = len(open_rows)
    stays = f"{WORDS[opened]} threat{' stays' if opened == 1 else 's stay'} open."
    falls = f"expected loss a year falls from {money(today)} to {money(after)} million dollars. {stays}"
    these = f"these {count(len(chosen))}" if len(chosen) > 1 else "this one"
    sentence = f"Build {these}: {falls}"
    if close:
        sentence = f"Too close to call between these two. With the first list below, {falls}"
    rank = e.ranking()
    left = e.loss(rank) - after
    if rank == chosen:
        ranking = "Ranking each item by itself, by loss removed per week, picks the same items here."
    else:
        names = join([lower_first(e.item[n]["short"]) for n in in_order(e, rank, None)])
        if first:
            compare = f"{money(abs(left))} million {'more' if left >= 0 else 'less'} than with your choice"
        else:
            compare = f"{money(left)} million more than this plan"
        ranking = (f"Ranking each item by itself, by loss removed per week, would pick {names}. "
                   f"That leaves {money(e.loss(rank))} million open, {compare}.")
    return {
        "quarter": quarter, "first": first, "sentence": sentence, "today": money(today), "after": money(after),
        "weeks_used": e.weeks(chosen), "weeks_available": e.data["weeks_available"],
        "chosen": steps, "threats": rows,
        "open": [{"name": r["short"], "tag": r["tag"], "carrier": r["carrier"]} for r in open_rows],
        "not_built": [e.item[n]["tag"] for n in e.names if n not in chosen],
        "ranking": ranking,
        "change": None if not first else {
            "price": price_line(e, free, chosen, first),
            "reason": "" if first in free else reason_line(e, chosen, first),
            "worth": "" if first in free else would_be_worth(e, free, first),
        },
        "sure": {
            "still_best": still, "draws": e.draws, "beats_runner": beats, "close": close,
            "runner": None if rival is None else [e.item[n]["short"] for n in in_order(e, rival, None)],
            "gap": None if gap is None else f"{abs(gap):.2f}",
            "limit": f"{e.data['close_limit']:g}",
            "test": settling_test(e, chosen, rival) if close else None,
        },
        "items": [{"id": n, "short": e.item[n]["short"]} for n in e.names],
    }
