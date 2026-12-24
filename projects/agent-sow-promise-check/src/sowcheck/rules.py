"""What a statement of work may promise, worked out from what discovery found. No model is used here."""
import math
import re
from functools import lru_cache

from .models import Deal, Step

LEVELS = ["manual", "suggest", "approve", "act"]
LEVEL_TEXT = {"manual": "Stays manual", "suggest": "Suggest only", "approve": "Person approves", "act": "Acts alone"}
# The accuracy an unattended step has to prove before anyone lets it act.
ACT_TARGET = {"reversible": 0.95, "costly": 0.99}
TARGETS = [0.99, 0.98, 0.97, 0.95, 0.93, 0.90, 0.85, 0.80]
BUILD_DAYS = {"api": (5, 1.2), "export": (8, 1.35), "screen": (15, 1.7)}
GUARD_DAYS = {"reversible": 2, "costly": 5, "irreversible": 8}
FIXED_WORK = [("Discovery and process mapping", 10), ("Agent orchestration", 10), ("Evaluation harness", 8),
              ("Security and data review", 5), ("Handover and early support", 12)]
LABEL_DAYS = 8


@lru_cache(maxsize=4096)
def cases_needed(target: float, expected: float) -> int | None:
    """Fewest labelled cases that show accuracy >= target with 95% confidence, if the agent scores `expected`.

    One-sided exact binomial test: with the errors we expect, the chance of doing that well by luck,
    were the true accuracy only `target`, must be 5% or less. None when it cannot be shown.
    """
    if target >= 1 or expected <= target:
        return None
    wrong = 1 - target
    k, pmf, below = 0, 1.0, 1.0  # for n = 0: P(errors == k) and P(errors <= k)
    for n in range(1, 5001):
        # One more case moves wrong * pmf of the probability from "k errors" to "k + 1 errors".
        below -= wrong * pmf
        pmf *= n / (n - k) * target if n > k else 0
        while k < math.ceil((1 - expected) * n - 1e-9):
            pmf *= (n - k) / (k + 1) * wrong / target
            k += 1
            below += pmf
        if below <= 0.05:
            return n
    return None


def provable(step: Step) -> float | None:
    for t in TARGETS:
        need = cases_needed(t, step.spike_accuracy)
        if need is not None and need <= step.labelled:
            return t
    return None


def pct(x: float) -> str:
    return f"{x * 100:.10g}%"


def ceiling(step: Step) -> tuple[str, list[str]]:
    """The most the agent may be allowed to do on this step, and every reason that holds it there."""
    limits: list[tuple[str, str]] = []
    if step.access == "none":
        return "manual", ["The system has no API, export or usable screen."]
    if step.access == "export":
        limits.append(("suggest", "Only an export is available, so the agent cannot write back."))
    if step.access == "screen":
        limits.append(("approve", "Screen automation breaks when the screen changes, so a person checks each action."))
    if step.consequence == "irreversible":
        limits.append(("approve", "A wrong action cannot be undone, so a person approves it."))
    else:
        target = ACT_TARGET[step.consequence]
        need = cases_needed(target, step.spike_accuracy)
        if need is None:
            limits.append(("approve", f"The prototype scored {pct(step.spike_accuracy)}, which is not above the "
                                      f"{pct(target)} needed to act alone."))
        elif step.labelled < need:
            limits.append(("approve", f"Showing {pct(target)} takes {need} labelled cases; there are {step.labelled}."))
    if not limits:
        return "act", [f"Has an API, a mistake can be fixed, and there are enough labelled cases to show "
                       f"{pct(ACT_TARGET[step.consequence])}."]
    level = min((lv for lv, _ in limits), key=LEVELS.index)
    return level, [why for _, why in limits]


def estimate(deal: Deal) -> dict:
    items = []
    for s in deal.steps:
        if s.access == "none":
            continue
        days, spread = BUILD_DAYS[s.access]
        items.append((f"Connect: {s.name} ({s.access})", days, spread, "build"))
        items.append((f"Guardrails: {s.name} ({s.consequence})", GUARD_DAYS[s.consequence], 1.25, "build"))
        need = cases_needed(0.95, s.spike_accuracy)
        if need is None or s.labelled < need:
            items.append((f"Label and test cases: {s.name}", LABEL_DAYS, 1.5, "discovery"))
    for name, days in FIXED_WORK:
        phase = "discovery" if name.startswith(("Discovery", "Evaluation")) else "build"
        items.append((name, days, 1.3, phase))
    rows = [{"item": n, "likely": d, "buffered": round(d * f, 2), "phase": ph} for n, d, f, ph in items]
    likely = sum(r["likely"] for r in rows)
    buffered = math.ceil(sum(r["buffered"] for r in rows) - 1e-9)
    disc = math.ceil(sum(r["buffered"] for r in rows if r["phase"] == "discovery") - 1e-9)
    keep = 1 - deal.margin
    hours = saved = 0.0
    for s in deal.steps:
        level = ceiling(s)[0]
        share = {"act": s.spike_accuracy, "approve": 0.6, "suggest": 0.3, "manual": 0.0}[level]
        h = s.volume * s.minutes / 60
        hours += h
        saved += h * share
    value = saved * deal.hourly_rate
    return {
        "rows": rows, "likely_days": likely, "buffered_days": buffered,
        "cost_likely": round(likely * deal.day_cost), "cost_buffered": round(buffered * deal.day_cost),
        "floor": round(buffered * deal.day_cost / keep),
        "weeks_likely": math.ceil(likely / (deal.team * 5)), "weeks_buffered": math.ceil(buffered / (deal.team * 5)),
        "discovery_price": round(disc * deal.day_cost / keep),
        "build_cap": round((buffered - disc) * deal.day_cost / keep),
        "hours_today": round(hours), "hours_saved": round(saved), "value_month": round(value),
    }


# ---- reading the statement of work

PATTERNS = {
    "autonomy": r"without (?:(?:any|an?|further|prior) )?(?:human|manual|person|people|approval|review|staff|touch)\w*"
                r"(?: \w+)?|\b(?:no|zero)[- ](?:human|manual|touch)\w*|fully[- ]automat\w*|end[- ]to[- ]end|"
                r"autonomous\w*|touchless|straight[- ]through|automatically|unattended|hands[- ](?:free|off)|"
                r"\b(?:on its own|by itself)\b",
    "rate": r"resolv\w*|handl\w*|process\w*|automat\w*|deflect\w*|clos\w*|complet\w*",
    "saving": r"\b(?:reduc\w*|cuts?|sav(?:e|es|ing|ings)|lower\w*|eliminat\w*|increas\w*|improv\w*|gains?)\b",
    "accuracy": r"accura\w*|correct\w*|precision|error rate|\bright (?:in|on|for)\b|"
                r"\b(?:no|zero) (?:errors?|mistakes?|hallucinations?)|error[- ]free",
    "guarantee": r"guarantee\w*|ensures?\b|will (?:save|reduce|eliminate|cut)\b|pays? for itself|"
                 r"return on investment|\bROI\b",
    "integration": r"integrat\w*|write[- ]back|connects? to|sync\w* with|interfac\w* with",
    "open": r"\b(?:all|any|every|unlimited|as needed|as required|including but not limited|ongoing|various)\b",
}
PERCENT = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(?:%|percent\b)", re.I)
DOLLARS = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?(k\b|m\b|thousand\b|million\b)?", re.I)
PERFECT = re.compile(r"\b(?:no|zero) (?:errors?|mistakes?|hallucinations?)|error[- ]free", re.I)
DURATION = re.compile(r"(\d{1,3})[- ](business[- ]days?|working[- ]days?|days?|weeks?|months?)", re.I)
WEEKS_PER = {"b": 1 / 5, "d": 1 / 7, "w": 1, "m": 52 / 12}  # working days are read as business days
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
DATE = re.compile(rf"\bby (?:the end of )?(?:{MONTHS}|Q[1-4])\b", re.I)
DELIVERY = re.compile(r"live|deliver|complet|deploy|production|timeline|duration", re.I)
AFTER_DELIVERY = re.compile(r"after (?:go[- ]live|delivery|acceptance)|hypercare|warranty", re.I)
OUT_OF_SCOPE = re.compile(r"out of scope|not in scope|excluded|not included|change (?:order|request)", re.I)
NEGATION = re.compile(r"\b(?:not|never|cannot)\b[^.;,]{0,30}$", re.I)
CLIENT_DUTY = re.compile(r"\b(?:client|customer) (?:(?:will|shall|must)"
                         r"(?! (?:receive|benefit|see|save|get|gain|have|be|own)\b)|provides)\b", re.I)
UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
SPELLED = re.compile(rf"\b(?:({'|'.join(TENS)})(?:[- ]({'|'.join(UNITS[1:10])}))?|({'|'.join(UNITS)}|hundred))"
                     r"(?=[- ](?:percent|%|(?:business |working )?days?|weeks?|months?)\b)", re.I)


def digits(text: str) -> str:
    """'ninety-five percent' and 'eight weeks' as figures, so the patterns read them."""
    def value(m: re.Match) -> str:
        if m[3]:
            return "100" if m[3].lower() == "hundred" else str(UNITS.index(m[3].lower()))
        return str(20 + 10 * TENS.index(m[1].lower()) + (UNITS.index(m[2].lower()) if m[2] else 0))
    return SPELLED.sub(value, text)


def sentences(sow: str) -> list[str]:
    out = []
    for line in sow.splitlines():
        out += [p.strip() for p in re.split(r"(?<=[.!?])\s+", line.strip()) if p.strip()]
    return out


def claims(kind: str, text: str) -> re.Match | None:
    for m in re.finditer(PATTERNS[kind], text, re.I):
        if not NEGATION.search(text[:m.start()]):
            return m
    return None


def covered(text: str, steps: list[Step]) -> list[Step]:
    low = text.lower()
    def named(step: Step) -> bool:
        words = [k.strip().lower() for k in step.keywords if k.strip()] or re.findall(r"[a-z]{5,}", step.name.lower())
        return any(re.search(rf"\b{re.escape(w)}", low) for w in words)

    quoted = [s for s in steps if f'"{s.name.lower()}"' in low]
    return quoted or [s for s in steps if named(s)] or list(steps)


def names(steps: list[Step]) -> str:
    n = [f"\"{s.name}\"" for s in steps]
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1]


def finding(kind, severity, why):
    return {"kind": kind, "severity": severity, "why": why}


def autonomy_rewrite(steps: list[Step]) -> str:
    by = {lv: [s for s in steps if ceiling(s)[0] == lv] for lv in LEVELS}
    parts = []
    for consequence, target in ACT_TARGET.items():
        alone = [s for s in by["act"] if s.consequence == consequence]
        if alone:
            parts.append(f"The agent acts on its own on {names(alone)} once it tests at {pct(target)} accuracy, "
                         "and a person reviews a sample.")
    if by["approve"]:
        parts.append(f"The agent prepares {names(by['approve'])}, and a named client user approves each action.")
    if by["suggest"]:
        parts.append(f"The agent suggests an answer for {names(by['suggest'])}, and a person enters it.")
    if by["manual"]:
        parts.append(f"{names(by['manual'])} stays manual.")
    return " ".join(parts)


def accuracy_rewrite(steps: list[Step]) -> str:
    parts = []
    for s in steps:
        if s.access == "none":
            continue
        t = provable(s)
        if t is None:
            parts.append(f"Accuracy of \"{s.name}\" is measured in discovery on client-labelled cases, "
                         "and the target is agreed before build.")
        else:
            parts.append(f"The acceptance target for \"{s.name}\" is {pct(t)} accuracy on {s.labelled} "
                         "client-labelled cases.")
    return " ".join(parts) or "No accuracy target applies, because these steps stay manual."


def integration_rewrite(steps: list[Step]) -> str:
    parts = []
    groups = [("api", "is limited to the APIs for {}."), ("export", "reads exports for {} and writes nothing back."),
              ("screen", "uses screen automation for {}, supported on the current screens only.")]
    for access, text in groups:
        got = [s for s in steps if s.access == access]
        if got:
            parts.append("The connection " + text.format(names(got)))
    none = [s for s in steps if s.access == "none"]
    if none:
        parts.append(f"{names(none)} stays manual.")
    return " ".join(parts)


def text_price(text: str, deal: Deal, est: dict) -> tuple[dict, str] | None:
    """A price in the text that is not the price being checked, and the sentence that states the right one."""
    amounts = {round(float(m[1].replace(",", "")) * {"k": 1e3, "t": 1e3, "m": 1e6}.get((m[2] or "")[:1].lower(), 1))
               for m in DOLLARS.finditer(text)}
    if (not amounts or not re.search(r"\b(?:fee|price|cap|capped)\b", text, re.I)
            or re.search(r"\bper\b|hour|a day|change order", text, re.I)):
        return None
    if deal.contract == "fixed":
        right, instead = {round(deal.fee)}, f"The fee is a fixed ${deal.fee:,.0f}."
    else:
        discovery, build = sentences(price_clause(est))
        right, instead = set(), []
        if re.search("discovery", text, re.I):
            right.add(est["discovery_price"])
            instead.append(discovery)
        if re.search(r"\bcap", text, re.I):
            right.add(est["build_cap"])
            instead.append(build)
        instead = " ".join(instead) or price_clause(est)
    if right and right <= amounts:
        return None
    return finding("price", "warn", "The price in this sentence is not the price checked below. "
                                    "One of the two is out of date."), instead


def check_line(text: str, deal: Deal, est: dict) -> tuple[list[dict], str | None]:
    steps = covered(text, deal.steps)
    found, rewrites = [], []
    for s in deal.steps:  # a quoted step name is a label, not a promise
        text = re.sub(f'"{re.escape(s.name)}"', '"step"', text, flags=re.I)
    text = digits(text)
    client_duty = CLIENT_DUTY.search(text)
    percents = [float(m[1]) / 100 for m in PERCENT.finditer(text)]
    autonomy = claims("autonomy", text)
    accuracy = claims("accuracy", text)
    if re.search("error rate", text, re.I):
        percents = [1 - p for p in percents]
    if PERFECT.search(text):
        percents.append(1.0)
    measured = percents or DOLLARS.search(text)
    guarantee = claims("guarantee", text) or (measured and not accuracy and claims("saving", text))
    rate = percents and not accuracy and not guarantee and (autonomy or claims("rate", text))

    if rate:
        # A share of work done alone is measured over every step, not just the ones the sentence names.
        total = sum(s.volume for s in deal.steps) or 1
        alone = sum(s.volume * s.spike_accuracy for s in deal.steps if ceiling(s)[0] == "act") / total
        if max(percents) > alone:
            found.append(finding("autonomy", "blocker",
                                 f"It promises {pct(max(percents))} of the work with no person. Discovery supports "
                                 f"at most {math.floor(alone * 100)}% of step actions running unattended."))
            rewrites.append(autonomy_rewrite(deal.steps))
    elif autonomy:
        short = [s for s in steps if ceiling(s)[0] != "act"]
        if short:
            why = " ".join(f"{s.name}: {ceiling(s)[1][0]}" for s in short)
            found.append(finding("autonomy", "blocker", f"It promises no person in the loop. {why}"))
            rewrites.append(autonomy_rewrite(steps))

    if percents and not guarantee and accuracy:
        target = max(percents)
        bad = []
        for s in (s for s in steps if s.access != "none"):
            need = cases_needed(target, s.spike_accuracy)
            if target >= 1:
                bad.append("No test can show 100%.")
                break
            if need is None:
                bad.append(f"{s.name}: the prototype scored {pct(s.spike_accuracy)}, not above {pct(target)}.")
            elif s.labelled < need:
                bad.append(f"{s.name}: showing {pct(target)} takes {need} labelled cases and there are {s.labelled}.")
        if bad:
            found.append(finding("accuracy", "blocker", "The client can fail you at acceptance. " + " ".join(bad)))
            rewrites.append(accuracy_rewrite(steps))

    dated = DELIVERY.search(text) and not AFTER_DELIVERY.search(text) and not client_duty
    span = DURATION.search(text)
    plan = (f"A team of {deal.team:g} likely needs {est['weeks_likely']} weeks, and "
            f"{est['weeks_buffered']} with the risk buffer.")
    planned = (f"Delivery is planned for {est['weeks_buffered']} weeks, counted from the day client access "
               "and labelled cases arrive.")
    if dated and span:
        weeks = int(span[1]) * WEEKS_PER["b" if span[2][0].lower() == "w" and "day" in span[2].lower()
                                         else span[2][0].lower()]
        if round(weeks, 6) < est["weeks_buffered"]:
            found.append(finding("timeline", "blocker" if round(weeks, 6) < est["weeks_likely"] else "warn",
                                 f"It promises {span[0].replace('-', ' ')}. {plan}"))
            rewrites.append(planned)
    elif dated and DATE.search(text):
        found.append(finding("timeline", "warn", "It fixes a calendar date, but the work starts only when the client "
                                                 f"gives access and labelled cases. {plan}"))
        rewrites.append(planned)

    if guarantee:
        found.append(finding("guarantee", "blocker",
                             "It commits to a business result that depends on the client's volumes and people, "
                             "with no measured baseline."))
        rewrites.append("The design aims to lower handling time. The baseline is measured in discovery and results "
                        "are reported monthly; savings are not guaranteed.")

    stated_limits = re.search(r"stays manual|screen automation|limited to", text, re.I)
    if claims("integration", text) and not stated_limits:
        blind = [s for s in steps if s.access == "none"]
        weak = [s for s in steps if s.access in ("screen", "export")]
        if blind or weak:
            why = []
            if blind:
                why.append(f"No interface exists for {names(blind)}.")
            if weak:
                why.append(f"{names(weak)} can only be reached by export or screen.")
            found.append(finding("integration", "blocker" if blind else "warn", " ".join(why)))
            rewrites.append(integration_rewrite(deal.steps))

    price = text_price(text, deal, est)
    if price:
        found.append(price[0])
        rewrites.append(price[1])

    limited = client_duty or OUT_OF_SCOPE.search(text)
    if not limited and claims("open", re.sub(PATTERNS["autonomy"], "", text, flags=re.I)):
        found.append(finding("open", "warn",
                             "Open-ended wording. The client can ask for more work inside the same fee."))
        if not rewrites:
            built = [s for s in deal.steps if s.access != "none"] or deal.steps
            rewrites.append(f"Scope covers these steps: {names(built)}. Other work is handled by change order.")
    return found, " ".join(rewrites) if found else None


def document_findings(deal: Deal, lines: list[str]) -> list[dict]:
    text = " ".join(lines)
    out = []
    if not CLIENT_DUTY.search(text):
        reachable = [s for s in deal.steps if s.access != "none"]
        out.append({**finding("client", "warn", "No duty is placed on the client, so late data is your overrun."),
                    "add": "The client will provide test access and labelled cases for "
                           f"{names(reachable or deal.steps)} before build starts."})
    if not re.search(r"\baccept(?:ance|ed)\b", text, re.I):
        out.append({**finding("acceptance", "warn", "Nothing says how the client accepts the work."),
                    "add": "Acceptance is a test run on client-labelled cases held back from the build."})
    return out


def price_clause(est: dict) -> str:
    return (f"Discovery is a fixed fee of ${est['discovery_price']:,}. The build is billed for time used, "
            f"up to a cap of ${est['build_cap']:,}.")


def unproven(deal: Deal) -> list[str]:
    out = []
    for s in deal.steps:
        if s.access == "screen":
            out.append(f"{s.name} depends on screen automation")
        need = cases_needed(0.95, s.spike_accuracy)
        if s.access != "none" and (need is None or s.labelled < need):
            out.append(f"{s.name} has too few labelled cases to test")
    return out


def money_findings(deal: Deal, est: dict) -> list[dict]:
    # A split contract is priced from the estimate itself, so no typed fee can undercut it.
    if deal.contract == "split":
        return []
    found = []
    if unproven(deal):
        found.append(finding("unproven", "warn", "One fixed fee carries work that is not yet proven. "
                                                 "Price discovery first, then cap the build."))
    if deal.fee < est["cost_buffered"]:
        found.insert(0, finding("fee", "blocker", f"The fee of ${deal.fee:,.0f} is below the delivery "
                                                  f"cost of ${est['cost_buffered']:,}, risk buffer included."))
    elif deal.fee < est["floor"]:
        found.insert(0, finding("fee", "warn", f"The fee covers cost but misses the {pct(deal.margin)} margin floor "
                                               f"of ${est['floor']:,}."))
    return found


def shape(deal: Deal, est: dict) -> dict:
    unknowns = unproven(deal)
    if unknowns:
        return {"name": "Fixed-fee discovery, then a capped build",
                "why": f"Sell discovery for ${est['discovery_price']:,} and cap the build at ${est['build_cap']:,}. "
                       f"Unproven today: {'; '.join(unknowns)}."}
    return {"name": "Fixed fee", "why": f"Interfaces and test cases are known, so a fixed fee at ${est['floor']:,} "
                                        "or more holds."}


def fixed_text(lines: list[dict], document: list[dict]) -> str:
    """Every flagged sentence replaced, every missing clause added, nothing said twice."""
    out: list[str] = []
    for line in lines:
        for sentence in sentences(line["rewrite"] or line["text"]):
            if sentence not in out:
                out.append(sentence)
    return "\n".join(out + [f["add"] for f in document if f["add"] not in out])


def check(deal: Deal) -> dict:
    est = estimate(deal)
    lines = []
    for i, text in enumerate(sentences(deal.sow)):
        found, rewrite = check_line(text, deal, est)
        severity = "blocker" if any(f["severity"] == "blocker" for f in found) else "warn" if found else "ok"
        lines.append({"n": i + 1, "text": text, "severity": severity, "findings": found, "rewrite": rewrite})
    document = document_findings(deal, [x["text"] for x in lines])
    if deal.contract == "split":
        # A stale price in the text is already flagged on its own line and replaced there.
        after = " ".join(x["rewrite"] or x["text"] for x in lines)
        unsaid = [s for s, amount in zip(sentences(price_clause(est)), (est["discovery_price"], est["build_cap"]),
                                         strict=True) if f"${amount:,}" not in after]
        if unsaid:
            document.append({**finding("price", "warn", "The SOW does not state the discovery price and "
                                                     "the build cap."),
                             "add": " ".join(unsaid)})
    money = money_findings(deal, est)
    price = est["discovery_price"] + est["build_cap"] if deal.contract == "split" else deal.fee
    value = est["value_month"]
    est["payback_months"] = round(price / value, 1) if value else None
    promise_blockers = sum(x["severity"] == "blocker" for x in lines)
    blockers = promise_blockers + sum(f["severity"] == "blocker" for f in money)
    warnings = sum(x["severity"] == "warn" for x in lines) + len(document) + sum(f["severity"] == "warn" for f in money)
    verdict = "stop" if blockers else "fix" if warnings or not lines else "ready"
    steps = []
    for s in deal.steps:
        level, why = ceiling(s)
        steps.append({"id": s.id, "name": s.name, "ceiling": level, "label": LEVEL_TEXT[level], "why": why})
    return {"verdict": verdict, "blockers": blockers, "warnings": warnings, "promise_blockers": promise_blockers,
            "lines": lines, "document": document, "money": money, "steps": steps, "estimate": est,
            "shape": shape(deal, est), "price": price, "fixed_sow": fixed_text(lines, document)}


def apply_all(deal: Deal) -> str:
    return check(deal)["fixed_sow"]
