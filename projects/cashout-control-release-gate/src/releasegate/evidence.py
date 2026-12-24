"""What a control change would really do, with a range, and whether that is enough to ship it."""
import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from .dataset import Frame
from .rules import BLOCK, PAY, VERIFY, Rule, decide, matches

DRAWS = 2000
MAX_BLIND = 0.10


class Assumptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_value: float = Field(22, ge=0, le=10_000, title="Cost of one real cash-out turned away, $")
    give_up: float = Field(0.12, ge=0, le=1, title="Real users who give up at an ID check, %")
    check_pass: float = Field(0.08, ge=0, le=1, title="Fraudsters who pass an ID check, %")
    check_cost: float = Field(0.35, ge=0, le=1_000, title="Cost of one ID check, $")
    window_days: int = Field(30, ge=1, le=120, title="Days a partner can still reverse")
    lockout_cap: float = Field(1.0, ge=0, le=1_000,
                               title="Limit: extra real users' cash-outs turned away per 1,000")
    loss_cap: float = Field(150, ge=0, le=1_000_000, title="Limit: extra fraud paid out per week, $")
    min_groups: int = Field(8, ge=1, le=1_000, title="Limit: separate groups needed")

    def moved(self) -> str:
        """The numbers someone changed from the starting ones, in the words of the page."""
        first = Assumptions()
        return "; ".join(f"{f.title}, {shown(k, getattr(self, k))} instead of {shown(k, getattr(first, k))}"
                         for k, f in Assumptions.model_fields.items() if getattr(self, k) != getattr(first, k))


def shown(key: str, value: float) -> str:
    """Shares are typed and read as percent."""
    percent = Assumptions.model_fields[key].title.endswith("%")
    return f"{round(value * (100 if percent else 1), 4):,.10g}"


def per_row(frame: Frame, decision: np.ndarray, a: Assumptions):
    """Weighted fraud loss, real cash-outs turned away and check cost for each cash-out."""
    fraud, real = frame.outcome == 1, frame.outcome == 0
    paid_share = np.select([decision == PAY, decision == VERIFY], [1.0, a.check_pass], 0.0)
    lost_share = np.select([decision == BLOCK, decision == VERIFY], [1.0, a.give_up], 0.0)
    loss = frame.weight * fraud * paid_share * frame.signal("amount")
    lost = frame.weight * real * lost_share
    checks = frame.weight * (decision == VERIFY) * a.check_cost
    return loss, lost, checks


def totals(frame: Frame, decision, a: Assumptions, mask=None) -> dict:
    loss, lost, checks = per_row(frame, decision, a)
    known_real = frame.weight * (frame.outcome == 0)
    if mask is not None:
        loss, lost, checks, known_real = loss * mask, lost * mask, checks * mask, known_real * mask
    real = known_real.sum()
    weeks = frame.weeks or 1
    return {"fraud_loss": loss.sum() / weeks, "locked_out": 1000 * lost.sum() / real if real else 0.0,
            "lost_users": lost.sum() / weeks,
            "cost": (loss.sum() + checks.sum() + a.user_value * lost.sum()) / weeks}


def status(point, worst, limit) -> str:
    """Lower is better. The whole range has to be on the right side of the limit."""
    return "pass" if worst <= limit else "unsure" if point <= limit else "fail"


def redraw(sums: np.ndarray) -> np.ndarray:
    """In batches: a rule that hits everyone has thousands of groups, and all draws at once would fill the memory."""
    rng = np.random.default_rng(7)
    return np.concatenate([rng.poisson(1.0, (DRAWS // 20, sums.shape[1])) @ sums.T for _ in range(20)])


def evaluate(frame: Frame, live: list[Rule], proposed: list[Rule], a: Assumptions, focus: Rule) -> dict:
    """Compare two policies. `focus` is the rule under review, used to explain the change in money."""
    before, after = decide(live, frame), decide(proposed, frame)
    changed = frame.judged & (before != after)
    now, then = totals(frame, before, a), totals(frame, after, a)
    parts = [x - y for x, y in zip(per_row(frame, after, a), per_row(frame, before, a), strict=True)]
    d_loss, d_lost, d_checks = parts
    d_cost = d_loss + d_checks + a.user_value * d_lost

    ids, index = np.unique(frame.group[changed], return_inverse=True)
    sums = np.array([np.bincount(index, weights=d[changed], minlength=len(ids)) for d in (d_cost, d_lost, d_loss)])
    size = np.abs(sums[0])
    groups = float(size.sum() ** 2 / (size**2).sum()) if size.any() else 0.0
    real = float((frame.weight * (frame.outcome == 0)).sum()) or 1.0
    weeks = frame.weeks or 1
    scale = np.array([-1 / weeks, 1000 / real, 1 / weeks])
    # Redraw whole groups, not cash-outs: forty accounts of one ring are not forty independent facts.
    draws = redraw(sums) * scale if len(ids) else np.zeros((1, 3))
    low, high = np.percentile(draws, [5, 95], axis=0)
    saving, people, loss = (float(x) for x in sums.sum(axis=1) * scale)

    blind = int((changed & frame.blind).sum())
    blind_share = blind / changed.sum() if changed.any() else 0.0
    broad = groups >= a.min_groups and blind_share <= MAX_BLIND
    gates = [
        {"key": "money", "label": "Saves money after all its costs", "value": saving, "low": float(low[0]),
         "high": float(high[0]), "limit": 0.0, "status": "pass" if low[0] > 0 else "unsure" if saving > 0 else "fail"},
        {"key": "people", "label": "Real users' cash-outs turned away, change per 1,000", "value": people, "low": float(low[1]),
         "high": float(high[1]), "limit": a.lockout_cap, "status": status(people, high[1], a.lockout_cap)},
        {"key": "loss", "label": "Fraud paid out, change per week", "value": loss, "low": float(low[2]),
         "high": float(high[2]), "limit": a.loss_cap, "status": status(loss, high[2], a.loss_cap)},
        {"key": "groups", "label": "Separate groups behind the result", "value": groups, "low": None, "high": None,
         "limit": float(a.min_groups), "status": "pass" if broad else "unsure"},
    ]
    result = {
        "live": now, "proposed": then,
        "change": {"net_saving": saving, "fraud_loss": loss, "locked_out": people,
                   "lost_users": float(d_lost.sum()) / weeks},
        "gates": gates,
        "bridge": bridge(frame, focus, before, after, changed, a),
        "evidence": {"groups": groups, "blind": blind, "changed": int(changed.sum()), "days": frame.days, "span": frame.days + a.window_days,
                     "judged": int(frame.judged.sum()), "open": int((~frame.judged).sum()), "rows": len(frame)},
        "groups": top_groups(frame, ids, sums[0], changed),
    }
    result["verdict"], result["reason"] = verdict(result, blind_share, a)
    return result


def bridge(frame, focus, before, after, changed, a: Assumptions) -> list[dict]:
    """From the money a rule touched to the money it saved. The steps always add up to the last line."""
    amount = frame.signal("amount")
    hit = matches(focus, frame)
    rest = hit & frame.judged
    fraud, real = frame.outcome == 1, frame.outcome == 0
    stopped = {PAY: 0.0, VERIFY: 1 - a.check_pass, BLOCK: 1.0}
    share = np.vectorize(stopped.get, otypes=[float])
    looser = bool((after < before)[changed].any())
    new_stop = share(after) - share(before)
    known = frame.weight * amount * changed
    claimed = float(amount[hit].sum())
    real_money = float((known * real).sum())
    saved = float((known * fraud * new_stop).sum())
    fraud_kept = float((known * fraud).sum()) - abs(saved)
    steps = [
        ("claimed", "Money this rule stops", claimed),
        ("open", "Partner can still reverse it, too early to say", -float(amount[hit & ~frame.judged].sum())),
        ("overlap", "Stopped either way, by other rules" if looser else "Already stopped by live rules",
         -float(amount[rest & ~changed].sum())),
    ]
    if looser:
        steps += [("kept", "Fraud the new version still stops", -fraud_kept),
                  ("leak", "Fraud it would now pay", -abs(saved))]
        last = ("saved", "Belongs to real users, now paid", real_money)
    else:
        steps += [("real", "Belongs to real users", -real_money), ("kept", "Fraud that passes the check", -fraud_kept)]
        last = ("saved", "Fraud loss really avoided", saved)
    gap = last[2] - sum(s[2] for s in steps)
    steps += [("gap", "Outcome never seen, or estimated from the let-through sample", gap), last]
    return [{"key": k, "label": text, "amount": round(v, 2)} for k, text, v in steps
            if k in ("claimed", "saved") or abs(v) >= 0.5]


def top_groups(frame, ids, cost, changed) -> list[dict]:
    total = np.abs(cost).sum() or 1
    found = []
    order = np.argsort(cost, kind="stable")
    helped, hurt = [i for i in order if cost[i] < 0], [i for i in order[::-1] if cost[i] > 0]
    for i in sorted([*helped[:3], *hurt[:3]], key=lambda i: -abs(cost[i])):
        rows = [frame.rows[j] for j in np.flatnonzero(changed & (frame.group == ids[i]))]
        whole = [frame.rows[j] for j in np.flatnonzero(frame.group == ids[i])]
        found.append({
            "accounts": len({r.account_id for r in whole}), "phones": len({r.device_id for r in whole}),
            "payouts": len({r.payout_id for r in whole}), "cashouts": len(rows),
            "partner": max({r.partner for r in rows}, key=[r.partner for r in rows].count),
            "outcome": "/".join(sorted({r.outcome for r in rows if r.outcome != "unknown"})) or "unknown",
            "effect": float(-cost[i]), "share": float(abs(cost[i]) / total)})
    return found


def money(x: float) -> str:
    return f"${abs(x):,.0f}"


def close(x: float, limit: float) -> str:
    """One decimal, or more when one decimal would read as equal to the limit."""
    return next((f"{x:.{n}f}" for n in (1, 2, 3) if round(x, n) != round(limit, n)), f"{x:.4f}")


def verdict(r: dict, blind_share: float, a: Assumptions) -> tuple[str, str]:
    gates = {g["key"]: g for g in r["gates"]}
    evidence, change = r["evidence"], r["change"]
    if evidence["days"] < 7:
        return "wait", (f"Only {max(evidence['days'], 0)} days are older than the {a.window_days} day reversal window. "
                        "At least 7 are needed.")
    if not evidence["changed"]:
        return "stop", "It changes no decision on the judged cash-outs, so there is nothing to gain."
    if blind_share > MAX_BLIND:
        return "wait", (f"{evidence['blind']} of the {evidence['changed']} cash-outs it changes were stopped and never "
                        "let through, so nobody knows who they were. Let a small random share through first.")
    failed = [k for k in ("people", "loss", "money") if gates[k]["status"] == "fail"]
    if failed:
        text = {
            "people": f"It turns away {close(change['locked_out'], a.lockout_cap)} more of every 1,000 cash-outs by real users. "
                      f"The limit is {a.lockout_cap:g}.",
            "loss": f"It pays out {money(change['fraud_loss'])} more fraud a week. The limit is {money(a.loss_cap)}.",
            "money": f"It costs {money(change['net_saving'])} a week more than it saves.",
        }
        return "stop", " ".join(text[k] for k in failed)
    if gates["groups"]["status"] != "pass":
        share = r["groups"][0]["share"] if r["groups"] else 0
        return "wait", (f"{share:.0%} of the effect comes from one linked group of {r['groups'][0]['accounts']} accounts. "
                        f"That counts as {evidence['groups']:.1f} separate groups and {a.min_groups} are needed.")
    unsure = [gates[k] for k in ("money", "people", "loss") if gates[k]["status"] == "unsure"]
    if unsure:
        names = {"money": "whether it saves money", "people": "how many real users' cash-outs it turns away",
                 "loss": "how much fraud it pays out"}
        return "wait", ("The likely range is still too wide to say " + " or ".join(names[g["key"]] for g in unsure)
                        + ". More weeks or a bigger let-through sample would settle it.")
    lost, paid = change["locked_out"], change["fraud_loss"]
    people = (f"{lost:.1f} more" if lost > 0.05 else f"{-lost:.1f} fewer" if lost < -0.05 else "no more")
    return "ship", (f"It saves {money(change['net_saving'])} a week after all its costs. It pays out {money(paid)} "
                    f"{'more' if paid > 0 else 'less'} fraud a week and turns away {people} of every 1,000 cash-outs "
                    "by real users.")
