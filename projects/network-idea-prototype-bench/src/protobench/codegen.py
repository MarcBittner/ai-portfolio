"""Starter files for the engineering team, filled from the checked spec by fixed templates."""

from __future__ import annotations

from pprint import pformat

from .spec import Spec


def files(spec: Spec, examples: list[dict]) -> dict[str, str]:
    body = pformat(spec.model_dump(), width=100, sort_dicts=False)
    cases = "".join(
        f"    ({e['id']!r}, {e['listed']}),\n" for e in examples
    )
    endpoint = f'''from fastapi import APIRouter

from protobench.engine import rows_for
from protobench.spec import Spec

SPEC = Spec.model_validate(
{body}
)

router = APIRouter()


@router.get("/prototype/rows")
def rows() -> list[dict]:
    return rows_for(SPEC)
'''
    test = f'''import pytest
from prototype import rows

CASES = [
{cases}]


@pytest.mark.parametrize("circuit,listed", CASES)
def test_acceptance(circuit, listed):
    assert (circuit in {{r["id"] for r in rows()}}) is listed
'''
    columns = columns_for(spec)
    kinds = {"id": "string", "customer": "string", "segment": "string", "cut_that_isolates": "string",
             "has_single_point": "boolean", "encrypted": "boolean"}
    fields = "".join(f"  {c}: {kinds.get(c, 'number')};\n" for c in columns)
    client = f'''export interface Row {{
{fields}}}

export async function fetchRows(base: string): Promise<Row[]> {{
  const res = await fetch(`${{base}}/prototype/rows`);
  if (!res.ok) throw new Error(`prototype ${{res.status}}`);
  return res.json();
}}
'''
    return {"prototype.py": endpoint, "test_prototype.py": test, "client.ts": client}


def columns_for(spec: Spec) -> list[str]:
    extra = [f.field for f in spec.filters if f.field != "segment"]
    if "has_single_point" in extra:
        extra.append("cut_that_isolates")
    if "transfer_hours" in extra:
        extra.insert(0, "free_gbps")
    return list(dict.fromkeys(["id", "customer", "segment", *extra]))
