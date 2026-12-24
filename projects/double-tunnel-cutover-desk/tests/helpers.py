import copy
from datetime import date

from twotunnel import commands, sample

DAY = date(2026, 3, 2)
_BASE = sample.build(DAY)


def lab_input(**changes) -> dict:
    s = copy.deepcopy(_BASE)
    s.update(changes)
    return s


def change(s: dict, box: str, cmds: str) -> dict:
    out = copy.deepcopy(s)
    out["boxes"][box]["config"] = commands.run(out["boxes"][box]["config"], cmds)
    return out
