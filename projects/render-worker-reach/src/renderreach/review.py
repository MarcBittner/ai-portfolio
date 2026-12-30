FIXES: dict = {}


class PlanError(ValueError):
    pass


def review(plan, fixes=()):
    return {"findings": [], "verdict": "pass", "gaps": []}
