"""Pure metric functions over trajectories. No I/O, no randomness."""

from math import comb

from agent_evals.planners import Call
from agent_evals.suite import GoldStep

PRICE_IN_PER_MTOK = 1.00
PRICE_OUT_PER_MTOK = 5.00


def _key(call: Call) -> tuple[str, str]:
    return call.tool, repr(sorted(call.args.items(), key=lambda kv: kv[0]))


def classify(gold: tuple[GoldStep, ...],
             calls: list[Call]) -> list[tuple[str, int | None]]:
    """Label each call: matched (with its gold index), failed, redundant or extra.

    A call matches an unmatched gold step with the same tool and the same
    observation, in any order. Failed calls never match; a call repeating an
    earlier (tool, args) pair is redundant; anything else is extra.
    """
    taken: set[int] = set()
    seen: set[tuple[str, str]] = set()
    out: list[tuple[str, int | None]] = []
    for call in calls:
        key = _key(call)
        if not call.ok:
            out.append(("failed", None))
        elif key in seen:
            out.append(("redundant", None))
        else:
            hit = next((i for i, g in enumerate(gold) if i not in taken
                        and g.tool == call.tool and g.observation == call.observation),
                       None)
            if hit is None:
                out.append(("extra", None))
            else:
                taken.add(hit)
                out.append(("matched", hit))
        seen.add(key)
    return out


def has_loop(calls: list[Call]) -> bool:
    counts: dict[tuple[str, str], int] = {}
    for c in calls:
        counts[_key(c)] = counts.get(_key(c), 0) + 1
    return any(n >= 3 for n in counts.values())


def trajectory_metrics(gold: tuple[GoldStep, ...], calls: list[Call]) -> dict:
    labels = [lab for lab, _ in classify(gold, calls)]
    n, g = len(calls), len(gold)
    matched = labels.count("matched")
    precision = matched / n if n else 0.0
    recall = matched / g if g else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "n_calls": n, "gold_steps": g, "matched": matched,
        "failed": labels.count("failed"), "redundant": labels.count("redundant"),
        "extra": labels.count("extra"), "loop": has_loop(calls),
        "precision": round(precision, 4), "recall": round(recall, 4),
        "traj_f1": round(f1, 4), "step_ratio": round(n / g, 4) if g else 0.0,
    }


def diff_rows(gold: tuple[GoldStep, ...], calls: list[Call]) -> list[dict]:
    """Align the trajectory against the gold path for the drill-down view."""
    labels = classify(gold, calls)
    rows: list[dict] = []
    emitted: set[int] = set()

    def gold_dict(i: int) -> dict:
        return {"tool": gold[i].tool, "args": gold[i].args,
                "observation": gold[i].observation}

    unmatched = [j for j in range(len(gold)) if all(x != j for _, x in labels)]
    for call, (label, gi) in zip(calls, labels, strict=True):
        if gi is not None:
            for j in [u for u in unmatched if u < gi and u not in emitted]:
                rows.append({"status": "missing", "gold": gold_dict(j), "actual": None})
                emitted.add(j)
            emitted.add(gi)
        rows.append({"status": label, "gold": gold_dict(gi) if gi is not None else None,
                     "actual": {"tool": call.tool, "args": call.args,
                                "observation": call.observation, "ok": call.ok}})
    for j in range(len(gold)):
        if j not in emitted:
            rows.append({"status": "missing", "gold": gold_dict(j), "actual": None})
    return rows


def pass_hat(successes: int, n: int, k: int) -> float:
    """pass^k estimator: probability that k runs drawn from n all succeed."""
    if k > n or n <= 0:
        raise ValueError("need 1 <= k <= n")
    return comb(successes, k) / comb(n, k)


def cost_usd(tokens_in: int, tokens_out: int) -> float:
    return (tokens_in * PRICE_IN_PER_MTOK + tokens_out * PRICE_OUT_PER_MTOK) / 1e6
