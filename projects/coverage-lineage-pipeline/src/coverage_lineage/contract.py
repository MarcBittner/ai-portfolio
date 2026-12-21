from pydantic import BaseModel, Field

CONTRACT_VERSION = "1.0.0"


class CoverageV1(BaseModel):
    coverage_id: int
    policy_id: str
    insured: str
    coverage_type: str
    limit_usd: float = Field(gt=0)
    deductible_usd: float | None
    effective: str
    expires: str
    reference_version: int
    source_ref: str


def to_contract(row: dict) -> CoverageV1:
    return CoverageV1(
        coverage_id=row["id"], policy_id=row["policy_id"], insured=row["insured"], coverage_type=row["coverage_type"],
        limit_usd=row["limit_usd"], deductible_usd=row["deductible_usd"], effective=row["effective"],
        expires=row["expires"], reference_version=row["ref_version"], source_ref=f"{row['source']}#{row['line']}")


def schema() -> dict:
    return {"version": CONTRACT_VERSION, "schema": CoverageV1.model_json_schema()}


def diff(proposed: dict[str, dict]) -> dict:
    """Compare a proposed field set (name -> {type, required}) with v1 and classify the change for consumers."""
    cur = CoverageV1.model_json_schema()
    cur_props = cur["properties"]
    cur_req = set(cur.get("required", []))
    removed = sorted(set(cur_props) - set(proposed))
    added = sorted(set(proposed) - set(cur_props))
    breaking = [f"removed field {f}" for f in removed]
    for f, spec in proposed.items():
        if f in cur_props:
            t = cur_props[f].get("type") or [x.get("type") for x in cur_props[f].get("anyOf", [])]
            if spec.get("type") not in (t if isinstance(t, list) else [t]):
                breaking.append(f"type of {f} changed")
        elif spec.get("required"):
            breaking.append(f"new required field {f}")
    if not breaking and added:
        verdict, bump = "compatible", "minor"
    elif breaking:
        verdict, bump = "breaking", "major"
    else:
        verdict, bump = "identical", "none"
    return {"verdict": verdict, "required_bump": bump, "breaking": breaking, "added": added,
            "removed": removed, "required_in_v1": sorted(cur_req)}
