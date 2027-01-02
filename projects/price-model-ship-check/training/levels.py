"""The price level of each month, from a generalized linear model fitted on training sales only."""

import numpy as np
import statsmodels.api as sm


def price_levels(data, per_kind=True):
    """Returns {kind: {month: log level relative to the last training month}}.

    Gamma with a log link: price = exp(kind + age + miles + grade + month), one month effect for each kind
    or, with per_kind=False, one for all kinds together.
    """
    kinds = sorted(set(data["kind"].tolist()))
    months = sorted(set(data["month"].tolist()))
    last = months[-1]
    columns = [(data["kind"] == k).astype(float) for k in kinds]
    columns += [data["age_years"].astype(float), data["miles"] / 1000.0, data["grade"].astype(float)]
    cells = []
    for kind in kinds if per_kind else [None]:
        for month in months[:-1]:
            cell = data["month"] == month
            if kind is not None:
                cell = cell & (data["kind"] == kind)
            if cell.any():
                columns.append(cell.astype(float))
                cells.append((kind, month))
    design = np.column_stack(columns)
    fit = sm.GLM(data["price"] / 1000.0, design, family=sm.families.Gamma(link=sm.families.links.Log())).fit()
    effects = dict(zip(cells, fit.params[len(kinds) + 3:], strict=True))
    return {k: {m: float(effects.get((k if per_kind else None, m), 0.0)) for m in months} for k in kinds}


def to_todays_level(data, levels):
    shift = np.array([levels[k][m] for k, m in zip(data["kind"].tolist(), data["month"].tolist(), strict=True)])
    return data["price"] * np.exp(-shift)
