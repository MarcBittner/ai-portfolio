"""Tradeoff memo for partner teams. The model may write it; code checks every number against computed facts."""
import re

from kpr import cost, gateway
from kpr.checks import check
from kpr.spec import Spec

SYSTEM = (
    "You are a Kubernetes platform lead writing to product, finance and security partners. Write 3 short "
    "sentences on the tradeoff between availability and cost for this service, then your recommendation. "
    "Use only numbers that appear in FACTS, written exactly as given."
)
NUMBER = re.compile(r"(?<![A-Za-z0-9.-])\$?\d(?:[\d,]*\d)?(?:\.\d+)?")


def facts(s: Spec) -> str:
    t = cost.tiers(s)
    chosen = next(x for x in t if x["chosen"])
    other = next(x for x in t if x["availability"] == (99.5 if s.availability != 99.5 else 99.9))
    c = cost.capacity(s)
    lines = [f"service {s.name}, team {s.team}, window 30 days"]
    for x in (chosen, other):
        tag = "chosen" if x is chosen else "alternative"
        lines.append(f"{tag}: {x['availability']}% availability, {x['downtime_min']} minutes of downtime, "
                     f"{x['replicas']} replicas, ${x['usd']:,} per month")
    lines.append(f"difference: ${abs(chosen['usd'] - other['usd']):,} per month")
    lines.append(f"capacity: needs {c['cpu_needed']:g} cores of {c['cpu_free']} free, {c['gpu_needed']} GPUs of {c['gpu_free']} free")
    lines.append(f"open platform findings: {len(check(s))}")
    return "\n".join(lines)


def _value(tok: str) -> float:
    return float(tok.lstrip("$").replace(",", ""))


def verify(text: str, fact_text: str) -> dict:
    allowed = {_value(t) for t in NUMBER.findall(fact_text)}
    used = NUMBER.findall(text)
    bad = [t for t in used if _value(t) not in allowed]
    return {"ok": bool(used) and not bad, "checked": len(used), "unsupported": bad,
            "reason": ("no figures at all" if not used else
                       f"figures not in the computed facts: {', '.join(bad)}" if bad else
                       f"all {len(used)} figures match the computed facts")}


def template(s: Spec) -> str:
    t = cost.tiers(s)
    chosen = next(x for x in t if x["chosen"])
    other = next(x for x in t if x["availability"] == (99.5 if s.availability != 99.5 else 99.9))
    diff = chosen["usd"] - other["usd"]
    gap = f"${abs(diff):,} per month {'more' if diff > 0 else 'less'}" if diff else "no extra cost at this traffic level"
    open_n = len(check(s))
    rec = (f"Recommendation: resolve the {open_n} open platform findings before approving." if open_n
           else f"Recommendation: approve {chosen['availability']}% and review the bill after 30 days.")
    return (f"{s.name} at {chosen['availability']}% allows {chosen['downtime_min']} minutes of downtime in 30 days "
            f"and costs ${chosen['usd']:,} per month on {chosen['replicas']} replicas. "
            f"The {other['availability']}% option allows {other['downtime_min']} minutes and costs ${other['usd']:,}, "
            f"so the chosen target is {gap}. {rec}")


def write(s: Spec, use_model: bool, visitor: str = "") -> dict:
    f, safe = facts(s), template(s)
    out = {"facts": f, "text": safe, "source": "template", "verify": verify(safe, f)}
    if not use_model:
        return out
    try:
        text, tier, label = gateway.chat(SYSTEM, "FACTS\n" + f, visitor, max_tokens=160)
    except gateway.GatewayError as e:
        return out | {"error": str(e)}
    v = verify(text, f)
    model = {"text": text.strip(), "tier": tier, "label": label, "verify": v}
    if v["ok"]:
        return out | {"text": text.strip(), "source": "model", "verify": v, "model": model}
    return out | {"model": model}
