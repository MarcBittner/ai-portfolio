"""The verdict and the memo in sentences. Every number comes from line.py."""


def usd(v: float) -> str:
    return f"-${abs(v):,.0f}" if round(v) < 0 else f"${v:,.0f}"


def some(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def share(p: float) -> str:
    return f"{p * 100:.1f}"


def headline(v: dict, c: dict) -> dict:
    where, unseen = c["where"], c["next"]
    alone, wrong = v["alone"], v["wrong"]
    proof = f"{some(alone, 'booking')} with {wrong or 'none'} wrong {'shows' if alone == 1 else 'show'}, with 95% confidence, that fewer " \
            f"than {share(v['bound'])} in 100 are wrong"
    kind = v["kind"]
    if kind == "nothing":
        return {"title": "The agent books nothing alone", "text": "Every order goes to a person. Take a check out below."}
    if kind == "stop":
        return {"title": f"Do not switch it on: {some(wrong, 'wrong booking')}",
                "text": f"In {where} the agent would have booked {wrong} of {alone} orders wrongly, "
                        f"worth {usd(c['wrong_value'])}. Nobody would have looked at them."}
    if kind == "not-worth":
        return {"title": "Not worth running with this line",
                "text": f"It saves {c['money']['net_hours']:,.0f} hours a quarter, worth {usd(c['money']['worth'])}. "
                        f"Running it costs {usd(c['terms'].running)}."}
    look = ("The one order it books alone is right." if alone == 1 else
            f"None of the {alone} orders it books alone is wrong.") if not wrong else \
        f"{wrong} of the {alone} it books alone {'is' if wrong == 1 else 'are'} wrong, which is within what you accept."
    if kind == "untested":
        return {"title": "Clean, but not proven", "text": f"{look} But the line was set on these same orders. " + (
            f"Try it on {unseen}, which had no say in it." if unseen else "Collect orders it has not seen, and try those.")}
    if kind == "used":
        return {"title": f"Clean, but {where} helped to set this line",
                "text": f"{look} The line or its reader was changed after {where} was opened, so this is no proof. " + (
                    f"Try it on {unseen}." if unseen else "No unseen month is left. Collect new orders before you sign.")}
    if kind == "confirm":
        weeks = some(v["weeks"], "week")
        return {"title": f"Switch it on, with a person confirming for about {weeks}",
                "text": f"{where} had no say in this line. {proof}. You accept {c['terms'].accept:g} in 100, and showing that takes "
                        f"{v['needed']:,}. So a person confirms the next {v['still_needed']:,}. If none is wrong, the agent books alone."}
    return {"title": "Switch it on", "text": f"{where} had no say in this line. {proof[0].upper() + proof[1:]}. "
                                             f"You accept {c['terms'].accept:g} in 100."}


def memo(v: dict, c: dict) -> dict:
    m, t, thing = c["money"], c["terms"], c["thing"]
    article, done = ("An", "booked") if thing == "order" else ("A", "finished")
    ready = v["kind"] in ("confirm", "go")
    lines = []
    if not ready:
        lines += [f"DRAFT, NOT READY TO SEND. {c['title']}. {c['text']}", ""]
    lines += [
        f"Subject: What the agent may {c['verb']} without a person", "",
        "The decision",
        c["title"] + "." if ready else "None yet.", "",
        "What it returns",
        f"The team spends about {m['baseline_hours']:,.0f} hours a quarter on {t.orders:,.0f} {thing}s. With this line the agent takes "
        f"{m['net_hours']:,.0f} of them, after spot checks{' and repairs' if m['repair_hours'] else ''}. At {usd(t.rate)} an hour that is "
        f"{usd(m['worth'])} a quarter, and {usd(m['net_quarter'])} after running costs of {usd(t.running)}.",
        f"Building it cost {usd(t.build)}. " + (f"It is paid back after {m['payback_months']:.1f} months at full use."
                                                if m["payback_months"] else "It does not pay this back."),
        f"The cost of an hour, of running and of building are assumptions. The minutes come from the log of past {thing}s.",
        f"Hours saved are not cash until the team is given other work. {article} {thing} the agent hands over is counted as no time saved.", "",
        "The evidence",
        f"Past {thing}s from {c['where']}: {c['cases']:,}. The agent would have {done} {v['alone']:,} alone, {v['wrong'] or 'none'} "
        f"of them wrongly. The true share of wrong ones is below {share(v['bound'])} in 100, with 95% confidence.",
        f"The largest {thing} it would {c['verb']} alone is worth {usd(c['largest'])}.", "",
        "What stays with people",
        *([f"- {n}: if not, a person decides" if thing == "order" else f'- Stopped by "{n}": a person decides'
           for n in c["active"]] or ["- Nothing. No check is in use."]),
        *([f"- Above {usd(c['limit'])} a person decides"] if c["limit"] is not None else []), "",
        "After it is switched on",
    ]
    if v["kind"] == "confirm":
        lines.append(f"A person confirms the next {v['still_needed']:,}, about {some(v['weeks'], 'week')} at this pace. "
                     "One wrong one stops the count and brings this memo back to you.")
    then = "After that" if v["kind"] == "confirm" else "Of what it does alone,"
    lines.append(f"{then} {t.audit:g} in 100 are looked at. A new kind of {thing}, a new reader or a changed check means a new test "
                 "on cases it has not seen.")
    return {"ready": ready, "text": "\n".join(lines)}
