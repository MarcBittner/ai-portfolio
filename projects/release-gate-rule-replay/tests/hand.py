"""Small cases, short enough to work out by hand."""

from gatereplay.replay import Rule
from gatereplay.tables import read_tables


def history(test="Book e2e", flow="Book", reruns=(), n=10, team="Scheduling"):
    """n shipped releases R1..Rn on 1..n October, one test, a rerun on the numbers given."""
    rel = "release,team,date,flows,state\n"
    res = "release,test,flow,layer,result\n"
    for i in range(1, n + 1):
        rel += f"R{i},{team},2026-10-{i:02d},{flow},shipped\n"
        res += f"R{i},{test},{flow},ui,{'passed on rerun' if i in reruns else 'passed'}\n"
    return rel, res


ESC = "escape,release,flow,severity,hours,found,what\n"


def data(rel, res, esc=""):
    return read_tables({"releases": rel, "results": res, "escapes": ESC + esc})


def rule(**kw):
    base = {"failed": True, "reruns": "hold", "flicker_percent": 20, "unproven": False, "scope": "changed", "teams_off": [],
            "hold_hours": 6, "sev1_hours": 80, "done": []}
    return Rule(**(base | kw))
