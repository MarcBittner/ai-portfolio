from buildorder.model import Plan


def make(engagements=None, builds=(), engineers=2, weeks=6, **hours):
    """One hour per scenario at every step, so each case can be worked out on paper."""
    pools = {"attack": 10, "run": 100, "grade": 5, "write": 10} | hours
    return Plan.model_validate({
        "weeks": weeks,
        "pools": {k: {"who": k, "hours": v} for k, v in pools.items()},
        "engineers": [{"from_week": 1, "count": engineers}] if isinstance(engineers, int) else engineers,
        "engagements": engagements or [report()],
        "builds": list(builds),
    })


def report(id="r1", scope=20, due=3, **extra):
    return {"id": id, "name": id, "domain": "misuse", "scope": scope, "due": due,
            "hours": {"attack": 1, "run": 1, "grade": 1, "write": 1}} | extra


def build(id, stage=None, cut=0.0, effort=2, crew=2, **extra):
    return {"id": id, "name": id, "stage": stage, "cut": cut, "effort": effort, "crew": crew} | extra
