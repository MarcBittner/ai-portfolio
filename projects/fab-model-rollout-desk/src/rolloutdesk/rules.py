"""The five checks a model must pass at one fab, and what the result allows."""
from dataclasses import dataclass

from scipy.special import betaincinv

ON, SILENT, HOLD = "on", "silent", "hold"
MIN_CATCH = 0.80
CONFIDENCE = 0.95
NEEDS_VERSION = "8.0"


@dataclass(frozen=True, slots=True)
class Wafer:
    lot: str
    setup: bool  # the lot was used to train the model or to set a limit
    bad: bool  # confirmed by measurement after the etch
    notebook: float
    product: float
    today: bool  # the limits running at the fab today raised an alarm


def lower_bound(caught: int, n: int) -> float:
    """One-sided 95% lower bound on the catch rate (Clopper-Pearson)."""
    return 0.0 if caught == 0 else float(betaincinv(caught, n - caught + 1, 1 - CONFIDENCE))


def wafers_needed(caught: int, n: int) -> int:
    """How many more bad wafers, all caught, would prove the catch rate."""
    more = 0
    while lower_bound(caught + more, n + more) < MIN_CATCH:
        more += 1
    return more


def at_least(version: str, wanted: str) -> bool:
    return [int(p) for p in version.split(".")] >= [int(p) for p in wanted.split(".")]


def alarm(w: Wafer, limit: float, keep_today: bool) -> bool:
    return w.product > limit or (keep_today and w.today)


def checks(wafers: list[Wafer], limit: float, false_alarm_limit: float, keep_today: bool = False,
           version: str | None = None) -> list[dict]:
    judged = [w for w in wafers if not w.setup]
    bad = [w for w in judged if w.bad]
    good = [w for w in judged if not w.bad]

    differ = [w for w in judged if abs(w.product - w.notebook) > limit / 1000]
    quiet = sum(w.notebook > limit >= w.product for w in differ)
    extra = sum(w.product > limit >= w.notebook for w in differ)
    lost = sum(w.today and not alarm(w, limit, keep_today) for w in bad)
    caught = sum(alarm(w, limit, keep_today) for w in bad)
    count = sum(alarm(w, limit, keep_today) for w in good)
    rate = 100 * count / len(good) if good else None
    bound = lower_bound(caught, len(bad))

    out = [
        {"id": "same", "ok": bool(judged) and not differ, "differ": len(differ), "n": len(judged), "quiet": quiet,
         "extra": extra},
        {"id": "back", "ok": lost == 0, "lost": lost, "today": sum(w.today for w in bad)},
        {"id": "proof", "ok": bound >= MIN_CATCH, "caught": caught, "n": len(bad), "bound": round(100 * bound, 1),
         "needed": wafers_needed(caught, len(bad))},
        {"id": "false", "ok": rate is not None and rate <= false_alarm_limit, "count": count, "n": len(good),
         "rate": None if rate is None else round(rate, 1), "max": false_alarm_limit},
    ]
    if version is not None:
        out.append({"id": "run", "ok": at_least(version, NEEDS_VERSION), "version": version,
                    "wanted": NEEDS_VERSION})
    return out


def decide(results: list[dict]) -> str:
    failed = {c["id"] for c in results if not c["ok"]}
    if failed & {"same", "run"}:
        return HOLD
    return SILENT if failed else ON
