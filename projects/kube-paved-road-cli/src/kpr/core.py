"""One result shape shared by the CLI and the web page."""
from kpr import cost, render
from kpr.checks import apply_defaults, check
from kpr.spec import read_request


def plan(text: str, fix: bool = False, use_model: bool = False, visitor: str = "") -> dict:
    r = read_request(text, use_model, visitor)
    spec = r["spec"]
    before = check(spec)
    if fix:
        spec = apply_defaults(spec)
    fields = {k: r["found"].get(k, {"value": v, "source": "platform default", "quote": ""}) for k, v in spec.dict().items()}
    for k, v in spec.dict().items():
        if fields[k]["value"] != v:
            fields[k] = {"value": v, "source": "platform fix", "quote": fields[k]["quote"]}
    return {"spec": spec, "fields": fields, "findings": check(spec), "found_before_fix": len(before), "model": r["model"],
            "cost": cost.monthly(spec), "tiers": cost.tiers(spec), "capacity": cost.capacity(spec),
            "files": render.files(spec)}
