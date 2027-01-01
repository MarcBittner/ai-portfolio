"""Lays the state file out as rows of boxes: one row for each thing the agent can hear."""

from . import labels
from .chart import CHART


def _box(chart, state, event=""):
    step = next((labels.STEPS[s] for s in chart.states[state].sends), "")
    return {"state": state, "name": labels.STATES[state], "step": step, "event": event}


def _follow(chart, state, event):
    """A box, then the boxes its own transitions lead to."""
    row, seen = [_box(chart, state, event)], {state}
    while True:
        onward = {}
        for name, target in chart.states[state].on.items():
            target = chart.leaf(target)
            if target != state:
                onward.setdefault(target, []).append(labels.EVENTS[name])
        if not onward:
            return row
        state, events = next(iter(onward.items()))
        row.append(_box(chart, state, " or ".join(events)))
        if state in seen or chart.states[state].final or state == chart.leaf(chart.initial):
            return row
        seen.add(state)


def lanes(chart=CHART):
    start = chart.leaf(chart.initial)
    rows = [[_box(chart, start)]]
    top = chart.states[chart.initial]
    for event, target in top.on.items():
        rows.append(_follow(chart, chart.leaf(target), labels.EVENTS[event]))
    drawn = {box["state"] for row in rows for box in row}
    rows += [[_box(chart, state)] for state in chart.leaves() if state not in drawn]
    return rows
