from .design import design
from .model import Discovery
from .poc import run_poc
from .qualify import qualify


def signoff(d: Discovery, accepted: list[str]) -> dict:
    """Sign-off needs complete blocking discovery, no failed check, and every open or conditional check accepted by name."""
    q = qualify(d)
    blockers = [f"discovery: {f} unknown" for f in q["blocking"]]
    if blockers:
        return {"signed": False, "blockers": blockers, "brief": ""}
    ds, poc = design(d), run_poc(d)
    for c in poc["checks"]:
        if c["status"] == "fail":
            blockers.append(f"failed: {c['name']}")
        elif c["status"] != "pass" and c["name"] not in accepted:
            blockers.append(f"{c['status']}, not accepted: {c['name']}")
    return {"signed": not blockers, "blockers": blockers, "brief": brief(d, q, ds, poc, not blockers)}


def brief(d: Discovery, q: dict, ds: dict, poc: dict, signed: bool) -> str:
    best = next(o for o in ds["options"] if o["id"] == ds["recommended"])
    others = [o for o in ds["options"] if o is not best]
    lines = [f"# {d.customer}: hybrid cloud storage solution brief", f"Status: {'architecture signed off' if signed else 'draft, not signed off'}", "", "## For executives",
             f"- {d.industry}; {d.capacity_tb:,.0f} TB today, {ds['capacity_tb']['year3']:,.0f} TB in three years.",
             f"- Recommended: {best['name']}, about ${best['cost_3y']:,.0f} over three years at planning prices.",
             *[f"- Compared: {o['name']}, ${o['cost_3y']:,.0f}" + (f" ({o['fits'][0]})" if o["fits"] else "") for o in others],
             "", "## For architects and storage administrators", *[f"- {x}" for x in best["parts"] + ds["lifecycle"] + ds["dr"]],
             "", "## Risks", *[f"- {r}" for r in ds["risks"] or ["None found from the discovery answers."]],
             "", "## POC results", *[f"- [{c['status']}] {c['name']}: {c['evidence']}" for c in poc["checks"]],
             "", "## Next step", f"- {q['cosell']['cloud']} co-sell: {q['cosell']['motion']}"]
    return "\n".join(lines) + "\n"
