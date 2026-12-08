"""Plan execution against the lake. Every number comes from SQL; nothing here calls a model."""

from btlake import data
from btlake.store import LATEST, Lake, digest, eod

ROLES = ("researcher", "agent")


def _cut(plan: dict) -> tuple[str, str]:
    k = plan.get("known_asof")
    return (eod(k), f"as known by the close of {k}") if k else (LATEST, "with the latest knowledge")


def _lineage(rows: list[dict]) -> list[dict]:
    return [{"valid_date": r["valid_date"], "value": r["value"], "known_at": r["known_at"], "vendor": r["vendor"],
             "batch_id": r["batch_id"], "flag": r["flag"]} for r in rows]


def _closes(lake: Lake, sec: str, known: str, lo: str, hi: str) -> dict[str, dict]:
    return {r["valid_date"]: r for r in lake.asof(known, sec, lo, hi)}


def _denied(lake: Lake, sec: str, role: str) -> str | None:
    ds = lake.dataset(sec)
    if role == "agent" and not ds["agent_ok"]:
        return f"Dataset {ds['name']} is {ds['license']}. The agent role cannot read it."
    return None


def _res(plan, status, cutoff_label, headline, table=None, versions=None, lineage=None, extra=None) -> dict:
    out = {"status": status, "plan": plan, "cutoff": cutoff_label, "headline": headline,
           "table": table or {"columns": [], "rows": []}, "versions": versions or [], "lineage": lineage or []}
    out.update(extra or {})
    out["digest"] = digest({k: out[k] for k in ("plan", "status", "table", "lineage")})
    return out


def _bday_back(d: str, n: int) -> str:
    days = [x.isoformat() for x in data.bdays()]
    return days[max(0, days.index(d) - n)]


def run(plan: dict, lake: Lake, role: str) -> dict:
    return {"close": _close, "return": _return, "rank": _rank, "universe": _universe}[plan["op"]](plan, lake, role)


def _need_sec(plan, lake, role, d):
    r = lake.resolve(plan["security"], d)
    if not r:
        return None, _res(plan, "abstained", "", f"No security in the lake matches {plan['security']!r}.")
    why = _denied(lake, r[0], role)
    if why:
        return None, _res(plan, "denied", "", why)
    return r, None


def _close(plan, lake, role):
    d = plan["date"]
    r, bad = _need_sec(plan, lake, role, d)
    if bad:
        return bad
    sec, tick = r
    known, label = _cut(plan)
    vers = lake.versions(sec, d)
    vis = _closes(lake, sec, known, d, d).get(d)
    for v in vers:
        v["visible"] = v["known_at"] <= known
    name = lake.name(sec)
    if not vis:
        if not vers:
            return _res(plan, "not_known", label, f"No close for {tick} on {d}: not a trading day in this "
                        f"feed, or outside the security's life.", versions=vers)
        first = vers[0]["known_at"][:10]
        return _res(plan, "not_known", label, f"The close of {tick} on {d} was not in the lake {label}; it "
                    f"first arrived on {first}.", versions=vers)
    later = [v for v in vers if v["known_at"] > known]
    hl = f"{tick} ({name}) closed at {vis['value']:.2f} on {d}, {label}."
    if later:
        hl += f" It was revised later to {later[-1]['value']:.2f} (known {later[-1]['known_at'][:10]})."
    elif len(vers) > 1:
        hl += f" This is a revision of an earlier value of {vers[0]['value']:.2f}."
    if plan["security"].upper() != tick:
        hl += f" {plan['security']} is the same security as {tick}, the ticker in force on that date."
    return _res(plan, "ok", label, hl, {"columns": ["ticker", "valid_date", "close", "known_at"],
                                        "rows": [[tick, d, vis["value"], vis["known_at"]]]},
                versions=vers, lineage=_lineage([vis]), extra={"value": vis["value"]})


def _return(plan, lake, role):
    a, b = sorted((plan["start"], plan["end"]))
    r, bad = _need_sec(plan, lake, role, a)
    if bad:
        return bad
    sec, tick = r
    known, label = _cut(plan)
    px = _closes(lake, sec, known, a, b)
    if a not in px or b not in px:
        miss = a if a not in px else b
        return _res(plan, "not_known", label, f"No close known for {tick} on {miss} {label}.")
    f = lake.split_factor(sec, a, known, b)
    raw = px[b]["value"] / px[a]["value"] - 1
    adj = px[b]["value"] / (px[a]["value"] / f) - 1
    hl = f"{tick} returned {adj * 100:+.1f}% from {a} to {b}, {label}."
    if f != 1.0:
        hl += (f" The raw prices fall {raw * 100:.1f}% only because of a {f:g}-for-1 split; "
               f"the start price is split-adjusted ({px[a]['value']:.2f} -> {px[a]['value'] / f:.2f}).")
    return _res(plan, "ok", label, hl,
                {"columns": ["ticker", "start", "end", "start_close", "end_close", "split_factor", "raw_return",
                             "adjusted_return"],
                 "rows": [[tick, a, b, px[a]["value"], px[b]["value"], f, round(raw, 4), round(adj, 4)]]},
                lineage=_lineage([px[a], px[b]]), extra={"adjusted_return": round(adj, 4)})


def _rank_once(lake, d, n, known, universe, role):
    start = _bday_back(d, n)
    rows, skipped = [], []
    for sec in universe:
        tick = lake.ticker_on(sec, d)
        if _denied(lake, sec, role):
            skipped.append([tick, "dataset licence: agent role cannot read it"])
            continue
        px = _closes(lake, sec, known, start, d)
        if start not in px or d not in px:
            skipped.append([tick, f"no close known for {start if start not in px else d}"])
            continue
        f = lake.split_factor(sec, start, known, d)
        ret = px[d]["value"] / (px[start]["value"] / f) - 1
        rows.append({"sec": sec, "ticker": tick, "ret": round(ret, 4), "a": px[start], "b": px[d]})
    rows.sort(key=lambda r: (-r["ret"], r["sec"]))
    return start, rows, skipped


def _rank(plan, lake, role):
    d, n = plan["date"], plan["lookback"]
    known = plan.get("known_asof")
    pit_k = eod(known or d)
    start, pit, pit_skip = _rank_once(lake, d, n, pit_k, lake.universe(d, pit_k), role)
    _, hind, _ = _rank_once(lake, d, n, LATEST, lake.universe(data.END.isoformat(), LATEST), role)
    hmap = {r["ticker"]: i + 1 for i, r in enumerate(hind)}
    pmap = {r["sec"]: r for r in pit}
    leaks = []
    for i, r in enumerate(hind):
        if r["sec"] not in pmap:
            leaks.append(f"{r['ticker']}: in the hindsight list but its price was not known on {d}")
            continue
        p = pmap[r["sec"]]
        for k, lab in (("a", "start"), ("b", "end")):
            if r[k]["value"] != p[k]["value"]:
                leaks.append(f"{r['ticker']}: {lab} close {p[k]['value']:.2f} on {p[k]['valid_date']}, "
                             f"restated to {r[k]['value']:.2f} on {r[k]['known_at'][:10]}")
    gone = [t for t in (lake.ticker_on(r["sec"], d) for r in pit) if t not in hmap]
    leaks += [f"{t}: delisted later, so hindsight (current universe only) drops it: survivorship bias"
              for t in gone]
    hl = (f"Using only what was known on {d}, the {n}-day return ranking is "
          + ", ".join(f"{r['ticker']} {r['ret'] * 100:+.1f}%" for r in pit)
          + f". With today's data and today's universe the list differs in {len(leaks)} way(s).")
    return _res(plan, "ok", f"as known by the close of {known or d}", hl,
                {"columns": ["rank", "ticker", f"{n}d_return", "start_close", "end_close"],
                 "rows": [[i + 1, r["ticker"], r["ret"], r["a"]["value"], r["b"]["value"]]
                          for i, r in enumerate(pit)]},
                lineage=_lineage([x for r in pit for x in (r["a"], r["b"])]),
                extra={"hindsight": {"columns": ["rank", "ticker", f"{n}d_return"],
                                     "rows": [[i + 1, r["ticker"], r["ret"]] for i, r in enumerate(hind)]},
                       "leaks": leaks, "skipped": pit_skip, "start": start})


def _universe(plan, lake, role):
    d = plan["date"]
    known, label = _cut(plan)
    secs = lake.universe(d, known)
    now = set(lake.universe(data.END.isoformat(), LATEST))
    rows = []
    for s in secs:
        if _denied(lake, s, role):
            rows.append([lake.ticker_on(s, d), lake.name(s), "withheld: dataset licence"])
            continue
        rows.append([lake.ticker_on(s, d), lake.name(s), "listed today" if s in now else "since delisted"])
    gone = [r[0] for r in rows if r[2] == "since delisted"]
    hl = f"{len(secs)} securities were listed on {d}, {label}: " + ", ".join(r[0] for r in rows) + "."
    if gone:
        hl += f" {', '.join(gone)} left the lake later; a universe built from today's list would silently drop it."
    return _res(plan, "ok", label, hl, {"columns": ["ticker", "name", "status"], "rows": rows})
