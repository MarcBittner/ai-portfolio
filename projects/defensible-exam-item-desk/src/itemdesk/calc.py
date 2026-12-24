"""Works a calculation item from the numbers in its stem: each answer a candidate can defend, and each usual mistake."""
import math
import re
import statistics
from dataclasses import dataclass, field
from functools import lru_cache

NUM = r"(\d[\d,]*(?:\.\d+)?|\.\d+)"
# Control chart constants by subgroup size: A2, D3, D4 (X-bar and R charts).
CHART = {2: (1.880, 0, 3.267), 3: (1.023, 0, 2.574), 4: (0.729, 0, 2.282), 5: (0.577, 0, 2.114), 6: (0.483, 0, 2.004),
         7: (0.419, 0.076, 1.924), 8: (0.373, 0.136, 1.864), 9: (0.337, 0.184, 1.816), 10: (0.308, 0.223, 1.777)}
WORDS = {"two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
         "twelve": "12"}


@dataclass
class Reading:
    value: float
    name: str
    say: str = ""  # the sentence that makes the stem ask for exactly this


@dataclass
class Worked:
    kind: str
    title: str
    unit: str  # "", "%" (value is a share), or a word
    values: dict
    right: list  # every reading the stem leaves open
    mistakes: list
    missing: list = field(default_factory=list)
    unused: list = field(default_factory=list)  # numbers in the stem the calculation has no place for


class Unreadable(ValueError):
    pass


def num(text: str) -> float:
    return float(text.replace(",", ""))


def find(stem: str, *patterns: str) -> float | None:
    for p in patterns:
        m = re.search(p.replace("NUM", NUM), stem, re.I)
        if m:
            return num(next(g for g in m.groups() if g))
    return None


def shares(stem: str) -> list[float]:
    """Percentages, or decimals below one, in the order of the text."""
    found = re.findall(NUM + r"\s*(?:%|percent)", stem)
    return [num(x) / 100 for x in found] if found else [float(x) for x in re.findall(r"(?<![\d.])0?\.\d+", stem)]


def series(stem: str) -> list[float]:
    """The longest run of numbers separated by commas or 'and'."""
    runs = re.findall(r"\d+(?:\.\d+)?(?:(?:,\s*(?:and\s+)?|\s+and\s+)\d+(?:\.\d+)?){2,}", stem)
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", max(runs, key=len))] if runs else []


def has(stem: str, pattern: str) -> bool:
    return bool(re.search(pattern, stem, re.I))


def ask_for(open_: list[Reading], stem: str, cues: list[str]) -> list[Reading]:
    """Only the reading the stem names, or all of them when it names none."""
    named = [r for r, cue in zip(open_, cues, strict=True) if has(stem, cue)]
    return named if len(named) == 1 else open_


def others(all_: list[Reading], right: list[Reading]) -> list[Reading]:
    return [Reading(r.value, f"{r.name}, which the stem rules out") for r in all_ if r not in right]


# Each kind: read(stem) gives the values, work(values, stem) gives unit, open readings, mistakes.

def read_sigma(s):
    return {"dpmo": find(s, r"NUM\s*(?:DPMO|defects per million)", r"DPMO (?:of|is|=)\s*NUM")}


def work_sigma(v, s):
    if not 0 < v["dpmo"] < 1_000_000:
        raise Unreadable("DPMO must lie between 0 and 1,000,000")
    z = statistics.NormalDist().inv_cdf(1 - v["dpmo"] / 1e6)
    both = [Reading(z + 1.5, "with the 1.5 sigma shift", "Assume the customary 1.5 sigma shift."),
            Reading(z, "without a shift", "Do not apply a sigma shift.")]
    plain = has(s, r"(do not|don't|without|no|ignor\w+|excluding)\b[^.?]{0,30}\bshift")
    right = [both[1]] if plain else [both[0]] if has(s, r"\bshift") else both
    return "", right, others(both, right) + [Reading(z + 3, "adds the shift twice"), Reading(z - 1.5, "subtracts the shift")]


def read_dpmo(s):
    return {"defects": find(s, r"NUM\s*(?:defects|errors|mistakes)(?! per)", r"found NUM"),
            "units": find(s, r"NUM\s*(?:(?!defect|error)[a-z]+ )?(?:units|invoices|forms|orders|claims|parts|boards|records|applications|reports|cards)"),
            "opportunities": find(s, r"NUM\s*(?:defect |error )?(?:opportunities|places|fields|ways)", r"opportunities[^.\d]{0,20}NUM")}


def work_dpmo(v, s):
    d, u, o = v["defects"], v["units"], v["opportunities"]
    return "", [Reading(d / (u * o) * 1e6, "defects over units times opportunities, per million")], [
        Reading(d / u * 1e6, "leaves out the opportunities"), Reading(d / o * 1e6, "leaves out the units"),
        Reading(d / (u * o) * 1e5, "scales by 100,000"), Reading(d / (u * o) * 1e3, "scales by 1,000"),
        Reading(d / u * o * 1e6, "multiplies by the opportunities")]


def read_rty(s):
    return {"yields": shares(s)}


def work_rty(v, s):
    y = v["yields"]
    if len(y) < 2:
        raise Unreadable("a rolled yield needs at least two step yields")
    return "%", [Reading(math.prod(y), "product of the step yields")], [
        Reading(sum(y) / len(y), "averages the step yields"), Reading(min(y), "takes the weakest step"), Reading(y[-1], "takes the last step"),
        Reading(max(0, 1 - sum(1 - x for x in y)), "subtracts the losses from 100%"), Reading(1 - math.prod(y), "gives the loss, not the yield"),
        Reading(max(y), "takes the best step")]


def read_yield(s):
    return {"units": find(s, r"NUM\s*(?:units|invoices|forms|orders|claims|parts|boards|records|applications|reports|cards)"),
            "reworked": find(s, r"NUM\s*(?:\w+\s+){0,3}(?:reworked|corrected|repaired|need rework)"),
            "scrapped": find(s, r"NUM\s*(?:\w+\s+){0,3}(?:scrapped|rejected|thrown away)") or 0.0}


def work_yield(v, s):
    n, r, x = v["units"], v["reworked"], v["scrapped"]
    both = [Reading((n - r - x) / n, "first-pass yield, rework counted as a loss", "Give the first-pass yield, before any rework."),
            Reading((n - x) / n, "final yield, after rework", "Give the final yield, after rework.")]
    right = ask_for(both, s, [r"first[- ]pass|first[- ]time|throughput yield|before (any )?rework", r"final yield|after rework"])
    return "%", right, others(both, right) + [
        Reading((n - r) / n, "forgets the scrapped units"), Reading(r / n, "gives the rework rate"), Reading((r + x) / n, "gives the loss rate")]


def read_capability(s):
    m = re.search(rf"(?:between|from|spec\w*(?: limits)? (?:are|of))\s*{NUM}\s*(?:\w+\s*)?(?:and|to)\s*{NUM}", s, re.I)
    p = re.search(rf"{NUM}\s*(?:\w+\s*)?(?:±|\+/-|plus or minus)\s*{NUM}", s)
    lo, hi = (num(m[1]), num(m[2])) if m else (num(p[1]) - num(p[2]), num(p[1]) + num(p[2])) if p else (None, None)
    return {"lsl": find(s, r"(?:LSL|lower spec\w*(?: limit)?)[^.\d]{0,12}NUM") if lo is None else lo,
            "usl": find(s, r"(?:USL|upper spec\w*(?: limit)?)[^.\d]{0,12}NUM") if hi is None else hi,
            "mean": find(s, r"(?:mean|average|centered at|centred at)[^.\d]{0,12}NUM"),
            "sd": find(s, r"(?:standard deviation|sigma)[^.\d]{0,12}NUM")}


def work_capability(v, s):
    lsl, usl, m, sd = v["lsl"], v["usl"], v["mean"], v["sd"]
    if sd <= 0 or usl <= lsl:
        raise Unreadable("the limits or the standard deviation make no sense")
    cp, up, down = (usl - lsl) / (6 * sd), (usl - m) / (3 * sd), (m - lsl) / (3 * sd)
    both = [Reading(min(up, down), "Cpk, distance to the nearer limit", "Give Cpk."), Reading(cp, "Cp, spread only", "Give Cp.")]
    right = ask_for(both, s, [r"\bC_?pk\b", r"\bC_?p\b"])
    return "", right, others(both, right) + [
        Reading(max(up, down), "uses the farther limit"), Reading((usl - lsl) / (3 * sd), "divides by three standard deviations, not six"),
        Reading(min(up, down) / 2, "divides one side by six standard deviations"), Reading(min(up, down) * 3, "counts standard deviations, a z value")]


def read_limit(s):
    return {"mean": find(s, r"(?:grand mean|grand average|overall mean|process mean|mean of the means|X-double-bar)[^.\d]{0,14}NUM", r"mean[^.\d]{0,10}NUM"),
            "rbar": find(s, r"(?:average range|mean range|R-bar)[^.\d]{0,14}NUM"),
            "n": find(s, r"subgroups? (?:size )?(?:of|is|=)?\s*NUM", r"samples? of NUM", r"n\s*=\s*NUM")}


def work_limit(v, s):
    n = int(v["n"])
    if n not in CHART:
        raise Unreadable("the constants cover subgroups of 2 to 10")
    a2, _, d4 = CHART[n]
    up = not has(s, r"\blower control|\bLCL\b")
    way, m, r = (1 if up else -1), v["mean"], v["rbar"]
    out = [Reading(m + way * d4 * r, "uses D4, the constant for the range chart"), Reading(m + way * 3 * r, "adds three average ranges"),
           Reading(m - way * a2 * r, "gives the other limit"), Reading(m + way * r, "adds one average range"), Reading(d4 * r, "limit of the range chart")]
    out += [Reading(m + way * CHART[k][0] * r, f"uses A2 for a subgroup of {k}") for k in (n - 1, n + 1) if k in CHART]
    return "", [Reading(m + way * a2 * r, f"mean {'plus' if up else 'minus'} A2 times the average range, A2 = {a2}")], out


def read_spread(s):
    return {"data": series(s)}


def work_spread(v, s):
    d = v["data"]
    if len(d) < 3:
        raise Unreadable("a standard deviation needs at least three values")
    both = [Reading(statistics.stdev(d), "sample standard deviation, n - 1", "Treat the values as a sample."),
            Reading(statistics.pstdev(d), "population standard deviation, n", "Treat the values as the whole population.")]
    right = ask_for(both, s, [r"\bsample\b", r"\bpopulation\b"])
    return "", right, others(both, right) + [
        Reading(statistics.variance(d), "gives the variance"), Reading(statistics.pvariance(d), "gives the population variance"),
        Reading(max(d) - min(d), "gives the range"), Reading(statistics.mean(d), "gives the mean")]


def read_takt(s):
    hours, minutes = find(s, r"NUM[- ]hours?"), find(s, r"NUM\s*minutes? (?:of (?:work|production)|shift|(?:per|a|each) (?:shift|day))",
                                                       r"available (?:\w+ ){0,3}(?:is|of)\s*NUM\s*minutes?")
    breaks = 0.0
    for m in re.finditer(rf"(?:(two|three|2|3)\s+)?{NUM}[- ]minutes?\s*(?:\w+\s+){{0,2}}(?:breaks?|lunch|meetings?|stops?)", s, re.I):
        breaks += num(m[2]) * int(WORDS.get((m[1] or "1").lower(), m[1] or "1"))
    return {"minutes": minutes if minutes is not None else hours * 60 if hours is not None else None, "breaks": breaks,
            "demand": find(s, r"(?:demand|order|need|buy|require)s?\D{0,30}NUM", r"NUM\s*(?:units|orders|claims|parts|kits) (?:per|a|each) (?:shift|day)")}


def work_takt(v, s):
    t, b, d = v["minutes"], v["breaks"], v["demand"]
    # The stem's own unit decides, so the option may be in minutes or seconds.
    k = 60 if has(s, r"in seconds|how many seconds") else 1
    return "", [Reading((t - b) / d * k, "available time less breaks, over demand")], [
        *([Reading(t / d * k, "forgets to take out the breaks"), Reading((t + b) / d * k, "adds the breaks")] if b else []),
        Reading(d / (t - b) / k, "divides demand by time"), Reading((t - b) / d * (1 if k == 60 else 60), "gives the other time unit"),
        Reading(d / ((t - b) / 60), "gives units per hour")]


def length(s: str, *patterns: str) -> float | None:
    """A duration in minutes. UNIT stands for the unit that follows the number."""
    for p in patterns:
        m = re.search(p.replace("NUM", NUM).replace("UNIT", r"\s*(minutes?|hours?|days?)"), s, re.I)
        if m:
            return num(m[1]) * {"m": 1, "h": 60, "d": 1440}[m[2][0].lower()]
    return None


def read_pce(s):
    return {"value_added": length(s, r"NUMUNIT (?:\w+ ){0,3}(?:value[- ]add)", r"value[- ]add\w+[^.\d]{0,25}NUMUNIT"),
            "lead_time": length(s, r"(?:lead time|cycle time|total time|start to finish|end to end)[^.\d]{0,20}NUMUNIT", r"NUMUNIT (?:lead time|from start)")}


def work_pce(v, s):
    a, t = v["value_added"], v["lead_time"]
    if a >= t:
        raise Unreadable("the value-added time is not shorter than the lead time")
    return "%", [Reading(a / t, "value-added time over lead time")], [
        Reading(a / (t - a), "divides by the waiting time"), Reading((t - a) / t, "gives the share of waste"), Reading(t / a / 100, "divides the wrong way round")]


def read_little(s):
    return {"wip": find(s, r"NUM\s*(?:\w+ ){0,3}(?:in progress|in process|in the queue|open|waiting|WIP)", r"(?:WIP|work in progress)[^.\d]{0,20}NUM"),
            "rate": find(s, r"(?:completes?|finish(?:es)?|closes?|throughput|exit rate|delivers?|processes)[^.\d]{0,25}NUM")}


def work_little(v, s):
    w, r = v["wip"], v["rate"]
    return "", [Reading(w / r, "work in progress over throughput")], [
        Reading(w * r, "multiplies the two"), Reading(r / w, "divides the wrong way round"), Reading(w - r, "subtracts the two"), Reading(w, "repeats the work in progress")]


def read_oee(s):
    return {k: (num(m[1]) / 100 if (m := re.search(rf"{k}[^.\d]{{0,12}}{NUM}\s*(?:%|percent)", s, re.I) or re.search(rf"{NUM}\s*(?:%|percent) {k}", s, re.I)) else None)
            for k in ("availability", "performance", "quality")}


def work_oee(v, s):
    y = list(v.values())
    return "%", [Reading(math.prod(y), "availability x performance x quality")], [
        Reading(sum(y) / 3, "averages the three"), Reading(min(y), "takes the lowest of the three"), Reading(y[0] * y[1], "leaves out quality"),
        Reading(y[0] * y[2], "leaves out performance"), Reading(y[1] * y[2], "leaves out availability"), Reading(max(0, 1 - sum(1 - x for x in y)), "subtracts the losses from 100%")]


def read_sample(s):
    z = {90: 1.645, 95: 1.96, 99: 2.576}.get(int(find(s, r"NUM\s*(?:%|percent) confiden") or 0))
    return {"z": find(s, r"\bz\s*(?:=|of|is)\s*NUM") or z, "sd": find(s, r"(?:standard deviation|sigma)[^.\d]{0,12}NUM"),
            "margin": find(s, r"within (?:±\s*)?NUM", r"(?:margin of error|precision)[^.\d]{0,12}NUM")}


def work_sample(v, s):
    raw = (v["z"] * v["sd"] / v["margin"]) ** 2
    up = math.ceil(raw - 1e-9)
    return "", [Reading(up, "rounded up to a whole unit")], [
        *([Reading(math.floor(raw), "rounds down, which misses the margin")] if up != math.floor(raw) else []),
        Reading(math.ceil(v["z"] * v["sd"] / v["margin"]), "forgets to square"), Reading(math.ceil((v["sd"] / v["margin"]) ** 2), "leaves out the confidence level"),
        Reading(math.ceil(v["z"] * v["sd"] ** 2 / v["margin"]), "squares only the standard deviation"), Reading(up * 2, "doubles the sample")]


def read_rpn(s):
    return {k: find(s, rf"{k}[^.\d]{{0,12}}NUM") for k in ("severity", "occurrence", "detection")}


def work_rpn(v, s):
    a, b, c = v.values()
    return "", [Reading(a * b * c, "severity x occurrence x detection")], [
        Reading(a + b + c, "adds the three ratings"), Reading(a * b, "leaves out detection"), Reading(a * c, "leaves out occurrence"),
        Reading(b * c, "leaves out severity"), Reading(a * b * (11 - c), "turns the detection scale round"), Reading(max(a, b, c), "takes the highest rating")]


def read_budget(s):
    days = find(s, r"NUM[- ]days?")
    weeks = find(s, r"NUM[- ]weeks?")
    return {"target": max(shares(s), default=None), "days": days or (weeks * 7 if weeks else 0.0)}


def work_budget(v, s):
    k = 1 - v["target"]
    if not 0 < k < 1:
        raise Unreadable("the target must lie between 0% and 100%")

    def of(d):
        return d * 1440 * k
    if v["days"]:
        right = [Reading(of(v["days"]), f"{v['days']:g} days of minutes times the allowed failure")]
    elif has(s, r"twelfth of a year"):
        right = [Reading(of(365 / 12), "a twelfth of a year")]
    elif has(s, r"month"):
        right = [Reading(of(30), "a month of 30 days", "Take a month as 30 days."), Reading(of(28), "a rolling window of 28 days", "Use a rolling window of 28 days."),
                 Reading(of(365 / 12), "a twelfth of a year", "Take a month as one twelfth of a year."), Reading(of(31), "a month of 31 days", "Take a month as 31 days.")]
    else:
        raise Unreadable("the stem gives no period")
    d = v["days"] or 30
    windows = [] if len(right) > 1 else [Reading(of(x), f"takes a window of {x:.3g} days") for x in (28, 30, 365 / 12, 31) if of(x) != right[0].value]
    return "", right, [*windows, Reading(of(d) * 10, "slips by a factor of ten"), Reading(of(d) / 10, "slips by a factor of ten the other way"),
                       Reading(d * 24 * k, "works in hours"), Reading(of(7), "takes one week"), Reading(of(365), "takes a year"), Reading(of(1), "takes one day")]


def read_failure(s):
    return {"failed": find(s, r"NUM\s*(?:of (?:them|these|those)|deployments? (?:\w+ ){0,3}(?:caused|led|failed|needed)|(?:\w+ )?(?:caused|led to|needed|failed))"),
            "deployments": find(s, r"(?:of|out of) NUM\s*(?:\w+ )?(?:deployments|releases|changes)",
                                r"NUM\s*(?:\w+ )?(?:deployments|releases|changes)(?! (?:caused|led|failed|needed))")}


def work_failure(v, s):
    f, n = v["failed"], v["deployments"]
    if not 0 < f < n:
        raise Unreadable("failed deployments must be fewer than all deployments")
    return "%", [Reading(f / n, "failed deployments over all deployments")], [
        Reading(f / (n - f), "divides by the good deployments"), Reading((n - f) / n, "gives the success rate"), Reading(f / 100, "reads the count as a percentage"),
        Reading(n / f / 100, "divides the wrong way round")]


def read_middle(s):
    return {"data": series(s)}


def work_middle(v, s):
    d = v["data"]
    if len(d) < 3:
        raise Unreadable("needs at least three values")
    both = [Reading(statistics.median(d), "median", "Give the median."), Reading(statistics.mean(d), "mean", "Give the mean.")]
    right = ask_for(both, s, [r"\bmedian\b", r"\bmean\b|\baverage\b"])
    middle = d[len(d) // 2]
    return "", right, others(both, right) + [
        Reading(middle, "takes the middle of the unsorted list"), Reading(max(d), "takes the longest"), Reading(min(d), "takes the shortest"),
        Reading((max(d) + min(d)) / 2, "takes the middle of the extremes"), Reading(sum(d), "gives the total")]


KINDS = [
    # (kind, title, what the question asks for, reader, worker)
    ("dpmo", "Defects per million opportunities", r"what is the DPMO|\bDPMO\b[^.?]*\?|defects per million opportunities[^.?]*\?", read_dpmo, work_dpmo),
    ("sigma", "Sigma level", r"sigma level", read_sigma, work_sigma),
    ("rolled", "Rolled throughput yield", r"rolled (?:throughput )?yield|\bRTY\b", read_rty, work_rty),
    ("budget", "Error budget", r"error budget|downtime (?:is|does|may|can|are)[^?]*(?:allow|budget|permit)", read_budget, work_budget),
    ("limit", "Control limit of an X-bar chart", r"control limit|\b[UL]CL\b", read_limit, work_limit),
    ("capability", "Process capability", r"\bC_?pk?\b|capability", read_capability, work_capability),
    ("sample", "Sample size", r"sample size|how many (?:\w+ )?(?:should|must) be (?:sampled|measured|timed)", read_sample, work_sample),
    ("spread", "Standard deviation", r"standard deviation", read_spread, work_spread),
    ("takt", "Takt time", r"\btakt", read_takt, work_takt),
    ("efficiency", "Process cycle efficiency", r"(?:process )?cycle efficiency|\bPCE\b", read_pce, work_pce),
    ("oee", "Overall equipment effectiveness", r"\bOEE\b|overall equipment effectiveness", read_oee, work_oee),
    ("rpn", "Risk priority number", r"\bRPN\b|risk priority number", read_rpn, work_rpn),
    ("failure", "Change failure rate", r"change failure rate", read_failure, work_failure),
    ("little", "Lead time from work in progress", r"how long|(?:average|expected) (?:lead|waiting) time[^?]*\?|Little", read_little, work_little),
    ("middle", "Lead time for changes", r"lead time for changes|time to restore|recovery time", read_middle, work_middle),
    ("yield", "Yield", r"\byield\b", read_yield, work_yield),
]


def question(stem: str) -> str:
    """The sentence that asks."""
    parts = [p for p in re.split(r"(?<=[.?!:])\s+", stem.strip()) if p]
    return next((p for p in reversed(parts) if p.endswith("?")), parts[-1] if parts else "")


def digits(stem: str) -> str:
    return re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: WORDS[m[1].lower()], stem, flags=re.I)


def override(text: str, values: dict) -> dict:
    """'usl=10.6, yields=0.98/0.95' from the Read line wins over what was found in the stem."""
    out = dict(values)
    for part in filter(None, (p.strip() for p in text.split(","))):
        name, eq, value = (x.strip() for x in part.partition("="))
        if not eq or name not in values:
            raise Unreadable(f"Read line: {part[:40]!r} is none of {', '.join(values)}")
        try:
            many = [float(x) for x in value.split("/")]
        except ValueError:
            raise Unreadable(f"Read line: {value[:30]!r} is not a number") from None
        if not all(math.isfinite(x) for x in many):
            raise Unreadable(f"Read line: {value[:30]!r} is not a usable number")
        out[name] = many if name in ("data", "yields") else many[0]
    return out


def left_over(stem: str, kind: str, values: dict, reader) -> list[str]:
    """Numbers that can change without changing anything that was read. They may mean that the stem asks for something else."""
    counts = [len(v) for v in values.values() if isinstance(v, list)]
    out = []
    for m in re.finditer(NUM, stem):
        if num(m[1]) in counts or (kind == "sigma" and num(m[1]) == 1.5):
            continue
        end = m.end(1) - (m[1][-1] == ",")  # a comma after a number belongs to the sentence
        other = stem[:end - 1] + str((int(stem[end - 1]) + 1) % 10) + stem[end:]
        if reader(digits(other)) == values:
            out.append(stem[m.start(1):end])
            if len(out) == 5:
                break
    return out


@lru_cache(maxsize=512)
def work(stem: str, read_line: str = "") -> Worked | None:
    """None when the item asks for no calculation this file knows."""
    asked = question(stem)
    text = digits(stem)
    if not re.search(r"\d", text):
        return None
    for kind, title, pattern, reader, worker in KINDS:
        if not has(asked, pattern):
            continue
        try:
            values = override(read_line, reader(text))
        except OverflowError:
            raise Unreadable("the numbers are too large") from None
        if any(not math.isfinite(x) for v in values.values() if v is not None for x in (v if isinstance(v, list) else [v])):
            raise Unreadable("the numbers are too large")
        missing = [k for k, v in values.items() if v is None or v == []]
        if missing and all(v is None or v == [] or v == 0 for v in values.values()):
            return None
        if missing:
            return Worked(kind, title, "", values, [], [], missing)
        try:
            unit, right, mistakes = worker(values, stem)
        except ZeroDivisionError:
            raise Unreadable("a value of zero leaves nothing to divide by") from None
        except OverflowError:
            raise Unreadable("the numbers are too large") from None
        if any(not math.isfinite(r.value) for r in right):
            raise Unreadable("the numbers are too large")
        return Worked(kind, title, unit, values, right, [m for m in mistakes if math.isfinite(m.value)],
                      unused=[] if read_line else left_over(stem, kind, values, reader))
    return None


def option_number(text: str) -> tuple[float, float, bool] | None:
    """The number in an option, half of its last printed digit, and whether it is a percentage."""
    found = re.findall(r"-?" + NUM, text)
    if len(found) != 1:
        return None
    raw = found[0].replace(",", "")
    places = len(raw.partition(".")[2])
    value = float(raw) * (-1 if re.search(r"-\s*" + re.escape(found[0]), text) else 1)
    return value, 0.5 * 10 ** -places * 1.0001, bool(re.search(r"%|percent", text, re.I))


def fits(option: str, value: float, unit: str) -> bool:
    got = option_number(option)
    if got is None:
        return False
    n, slack, percent = got
    return abs(n - (value * 100 if unit == "%" and (percent or n > 1) else value)) <= slack


def written(value: float, like: str, unit: str) -> str:
    """The value printed the way another option of the item is printed."""
    m = re.search(NUM, like)
    if not m:
        return f"{value:g}"
    places = len(m[1].partition(".")[2])
    shown = value * 100 if unit == "%" and re.search(r"%|percent", like, re.I) else value
    return like[:m.start()].replace("-", "") + f"{shown:,.{places}f}" + like[m.end():]
