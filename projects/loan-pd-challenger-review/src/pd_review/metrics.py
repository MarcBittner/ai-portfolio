import numpy as np
from sklearn.metrics import brier_score_loss, roc_auc_score


def ks(y: np.ndarray, p: np.ndarray) -> float:
    order = np.argsort(p, kind="stable")
    bad = np.cumsum(y[order]) / y.sum()
    good = np.cumsum(1 - y[order]) / (len(y) - y.sum())
    return float(np.max(np.abs(good - bad)))


def discrimination(y: np.ndarray, p: np.ndarray) -> dict:
    auc = float(roc_auc_score(y, p))
    return {"auc": round(auc, 4), "gini": round(2 * auc - 1, 4), "ks": round(ks(y, p), 4), "brier": round(float(brier_score_loss(y, p)), 5)}


def calibration(y: np.ndarray, p: np.ndarray, bins: int = 10) -> list[dict]:
    order = np.argsort(p, kind="stable")
    return [{"decile": i + 1, "loans": len(ix), "predicted_pct": round(100 * float(p[ix].mean()), 2), "actual_pct": round(100 * float(y[ix].mean()), 2)}
            for i, ix in enumerate(np.array_split(order, bins))]


def calibration_error(table: list[dict]) -> float:
    total = sum(r["loans"] for r in table)
    return round(sum(r["loans"] * abs(r["predicted_pct"] - r["actual_pct"]) for r in table) / total, 2)


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    expected, actual = expected[~np.isnan(expected)], actual[~np.isnan(actual)]
    edges = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.clip(np.histogram(expected, edges)[0] / len(expected), 1e-4, None)
    a = np.clip(np.histogram(actual, edges)[0] / len(actual), 1e-4, None)
    return round(float(np.sum((a - e) * np.log(a / e))), 4)


def cutoff_for_bad_rate(p: np.ndarray, target: float) -> float:
    """Highest PD cut-off whose approved book has a mean predicted PD at or under the target."""
    s = np.sort(p)
    running = np.cumsum(s) / np.arange(1, len(s) + 1)
    n = int(np.searchsorted(running, target, side="right"))
    return float(s[max(n - 1, 0)])


def adverse_impact_ratio(approved: np.ndarray, group: np.ndarray) -> float:
    return round(float(approved[group == 1].mean() / approved[group == 0].mean()), 3)
