"""State space (local linear trend Kalman filter) and a JEPA-style latent predictor, both in numpy."""
import math

import numpy as np

Z90 = 1.645


def _filter(y: np.ndarray, q: float, r: float, warm: int = 0):
    """One-step-ahead means and variances for a local linear trend; returns also the final state."""
    s = np.array([y[0], 0.0])
    p = np.diag([r * 10, r * 0.1])
    f = np.array([[1.0, 1.0], [0.0, 1.0]])
    qm = np.diag([q, q * 0.01])
    mu = np.empty(len(y))
    var = np.empty(len(y))
    nll = 0.0
    for t in range(len(y)):
        s = f @ s
        p = f @ p @ f.T + qm
        mu[t], var[t] = s[0], p[0, 0] + r
        if t >= warm:
            nll += 0.5 * (math.log(var[t]) + (y[t] - mu[t]) ** 2 / var[t])
        k = p[:, 0] / var[t]
        s = s + k * (y[t] - mu[t])
        p = p - np.outer(k, p[0])
    return mu, var, s, p, nll


def fit_ssm(y: np.ndarray) -> dict:
    scale = float(np.var(np.diff(y))) / 2 or 1.0
    best = min((_filter(y, scale * ratio, scale, warm=5)[4], ratio) for ratio in np.logspace(-3, 1, 17))
    return {"q": scale * best[1], "r": scale, "ratio": float(best[1])}


def score_ssm(params: dict, train: np.ndarray, hold: np.ndarray) -> dict:
    y = np.concatenate([train, hold])
    mu, var, *_ = _filter(y, params["q"], params["r"])
    mu, var = mu[len(train):], var[len(train):]
    err = hold - mu
    naive = hold - np.concatenate([[train[-1]], hold[:-1]])
    return {"rmse": float(math.sqrt(np.mean(err ** 2))), "naive_rmse": float(math.sqrt(np.mean(naive ** 2))),
            "coverage": float(np.mean(np.abs(err) <= Z90 * np.sqrt(var)))}


def forecast(params: dict, y: np.ndarray, h: int = 7) -> list[dict]:
    _, _, s, p, _ = _filter(y, params["q"], params["r"])
    f = np.array([[1.0, 1.0], [0.0, 1.0]])
    qm = np.diag([params["q"], params["q"] * 0.01])
    out = []
    for step in range(1, h + 1):
        s = f @ s
        p = f @ p @ f.T + qm
        sd = math.sqrt(p[0, 0] + params["r"])
        out.append({"step": step, "mean": float(s[0]), "lo": float(s[0] - Z90 * sd), "hi": float(s[0] + Z90 * sd)})
    return out


def fit_latent(x: np.ndarray, k: int = 2, ridge: float = 1.0) -> dict:
    """Encoder: standardise + top-k principal directions. Predictor: ridge map from latent_t to latent_t+1."""
    mu, sd = x.mean(0), x.std(0) + 1e-9
    z = (x - mu) / sd
    _, _, vt = np.linalg.svd(z, full_matrices=False)
    enc = vt[:k].T
    lat = z @ enc
    a, b = lat[:-1], lat[1:]
    w = np.linalg.solve(a.T @ a + ridge * np.eye(k), a.T @ b)
    return {"mu": mu, "sd": sd, "enc": enc, "w": w}


def score_latent(m: dict, x: np.ndarray) -> dict:
    lat = ((x - m["mu"]) / m["sd"]) @ m["enc"]
    pred = lat[:-1] @ m["w"]
    mse = float(np.mean((lat[1:] - pred) ** 2))
    base = float(np.mean((lat[1:] - lat[:-1]) ** 2))
    return {"mse": mse, "persistence_mse": base, "gain": 1 - mse / base}
