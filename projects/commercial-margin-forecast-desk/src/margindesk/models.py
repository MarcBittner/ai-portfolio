import math
import warnings

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.tsa.holtwinters import ExponentialSmoothing

FLAG_POINTS = 0.05


def score_quotes(quotes: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Fit the usual discount from deal shape and flag quotes far above it. Returns the quotes and the model R2."""
    frame = quotes.assign(log_units=np.log10(quotes["units"]))
    formula = "discount ~ log_units + C(channel) + C(segment) + C(family)"
    first = smf.ols(formula, frame).fit()
    # Refit without the far-off quotes so they do not raise the level they are judged against.
    fit = smf.ols(formula, frame[first.resid < FLAG_POINTS]).fit()
    expected = fit.predict(frame)
    gap = frame["discount"] - expected
    frame = frame.assign(expected=expected, gap=gap, flagged=gap > FLAG_POINTS)
    revenue = frame["units"] * frame["list_price"] * (1 - frame["discount"])
    frame = frame.assign(revenue=revenue, margin=revenue - frame["units"] * frame["unit_cost"])
    frame["leak"] = np.where(frame["flagged"], frame["gap"] * frame["units"] * frame["list_price"], 0.0)
    return frame, float(fit.rsquared)


def _holt(series: pd.Series, horizon: int) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = ExponentialSmoothing(series, trend="add", seasonal="mul", seasonal_periods=12).fit()
    return np.asarray(model.forecast(horizon))


def _mape(actual: np.ndarray, predicted: np.ndarray) -> float:
    return float(np.mean(np.abs(actual - predicted) / actual))


def forecast(series: pd.Series) -> dict:
    """Twelve months ahead, plus a backtest on the last six months against 'same month last year'."""
    train, held = series[:-6], series[-6:]
    ahead = _holt(series, 12)
    months = pd.date_range(series.index[-1], periods=13, freq="MS")[1:]
    return {
        "history": [[d.strftime("%Y-%m"), float(v)] for d, v in series.items()],
        "forecast": [[d.strftime("%Y-%m"), round(float(v), 1)] for d, v in zip(months, ahead)],
        "error_model": _mape(held.to_numpy(), _holt(train, 6)),
        "error_last_year": _mape(held.to_numpy(), series[-18:-12].to_numpy()),
    }


def scenario(units: float, list_price: float, unit_cost: float, price_change: float, elasticity: float) -> dict:
    """Constant-elasticity what-if on one year of forecast units."""
    base_revenue = units * list_price
    new_units = units * math.pow(1 + price_change, elasticity)
    revenue = new_units * list_price * (1 + price_change)
    return {
        "units": new_units,
        "revenue": revenue,
        "margin": revenue - new_units * unit_cost,
        "base_revenue": base_revenue,
        "base_margin": base_revenue - units * unit_cost,
    }
