"""Deterministic monthly backtest on the invented prices. Same rules in, same numbers out."""

import math

from index_chat.data import MONTHS, PRICES, UNIVERSE, month_label
from index_chat.methodology import REBALANCES, Methodology, select

START_MONTH = 12
BASE = 1000.0


def run(m: Methodology) -> dict:
    step = REBALANCES[m.rebalance]
    level = BASE
    weights: dict[str, float] = {}
    series = [round(level, 2)]
    turnovers: list[float] = []
    names: list[int] = []
    for month in range(START_MONTH, MONTHS - 1):
        if (month - START_MONTH) % step == 0:
            target = {h.sym: h.weight for h in select(m, month)}
            syms = set(target) | set(weights)
            turnovers.append(math.fsum(abs(target.get(s, 0.0) - weights.get(s, 0.0)) for s in syms) / 2)
            weights = target
            names.append(len(target))
        cash = 1.0 - math.fsum(weights.values())
        growth = {s: PRICES[s][month + 1] / PRICES[s][month] for s in weights}
        gross = cash + math.fsum(w * growth[s] for s, w in weights.items())
        level *= gross
        weights = {s: w * growth[s] / gross for s, w in weights.items()}
        series.append(round(level, 2))
    return {"series": series, "labels": [month_label(i) for i in range(START_MONTH, MONTHS)],
            "metrics": metrics(series, turnovers, names)}


def benchmark() -> list[float]:
    """Equal weight across every invented company, rebalanced monthly."""
    level = BASE
    out = [level]
    for month in range(START_MONTH, MONTHS - 1):
        level *= math.fsum(PRICES[c.sym][month + 1] / PRICES[c.sym][month] for c in UNIVERSE) / len(UNIVERSE)
        out.append(round(level, 2))
    return out


def metrics(series: list[float], turnovers: list[float], names: list[int]) -> dict:
    rets = [series[i + 1] / series[i] - 1 for i in range(len(series) - 1)]
    years = len(rets) / 12
    mean = math.fsum(rets) / len(rets)
    var = math.fsum((r - mean) ** 2 for r in rets) / max(1, len(rets) - 1)
    peak, mdd = series[0], 0.0
    for v in series:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1)
    return {
        "total_return_pct": round((series[-1] / series[0] - 1) * 100, 1),
        "cagr_pct": round(((series[-1] / series[0]) ** (1 / years) - 1) * 100, 1),
        "vol_pct": round(math.sqrt(var) * math.sqrt(12) * 100, 1),
        "max_drawdown_pct": round(mdd * 100, 1),
        "avg_turnover_pct": round(math.fsum(turnovers[1:]) / max(1, len(turnovers) - 1) * 100, 1),
        "rebalances": len(turnovers),
        "avg_names": round(math.fsum(names) / max(1, len(names)), 1),
    }
