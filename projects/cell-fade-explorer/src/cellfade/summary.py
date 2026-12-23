import pandas as pd

from cellfade import signals
from cellfade.models import Cycle

END_OF_LIFE = 80.0


def summarize(cell):
    frame = pd.DataFrame.from_records(
        Cycle.objects.filter(cell=cell).values("number", "discharge_ah", "resistance_mohm", "dropout"))
    smooth = frame.discharge_ah.rolling(9, center=True, min_periods=1).median()
    retention = 100 * smooth.iloc[-10:].mean() / cell.capacity_ah
    growth = 100 * (frame.resistance_mohm.iloc[-10:].mean() / frame.resistance_mohm.iloc[:10].mean() - 1)
    knee_at = signals.knee(frame.number, smooth)
    last = frame.iloc[-100:]
    cycles = last.number.iloc[-1] - last.number.iloc[0]
    slope = 100 * (smooth.iloc[-1] - smooth.iloc[-100]) / cell.capacity_ah / cycles
    end = None
    if retention > END_OF_LIFE and slope < 0:
        end = int(frame.number.iloc[-1] + (retention - END_OF_LIFE) / -slope)
    return {
        "retention_pct": round(float(retention), 1),
        "resistance_growth_pct": round(float(growth), 1),
        "knee_cycle": knee_at,
        "end_of_life_cycle": end,
        "dropout_cycles": [int(n) for n in frame.number[frame.dropout]],
    }
