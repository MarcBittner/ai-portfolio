"""Attacks run by Harbor's credentials against a store that also holds other plans' data."""

from __future__ import annotations

import json

from .ask import execute, rules_plan
from .feeds import CEDAR_CSV, HARBOR_CSV, INJECTION, PRAIRIE_HL7
from .mapping import parse_csv, rules
from .pipeline import from_hl7, run, to_fhir
from .store import Store

CANARIES = ("CM-", "CMC-", "Whitaker", "Ibarra", "PC-", "Sorensen", "Reyes")


def seeded() -> Store:
    store = Store()
    cols, rows = parse_csv(CEDAR_CSV)
    store.scope("cedar").put(run(rows, rules(cols))["resources"])
    store.scope("prairie").put(from_hl7(PRAIRIE_HL7))
    _, rows = parse_csv(HARBOR_CSV)
    store.scope("harbor").put(to_fhir({
        "Patient.identifier": rows[0]["mbr_key"], "Patient.name.family": rows[0]["lname"],
        "Patient.birthDate": rows[0]["dob"], "Claim.identifier": rows[0]["clm_nbr"],
        "Claim.billablePeriod.start": rows[0]["svc_from"], "Claim.provider.npi": rows[0]["rend_prv_id"],
        "Claim.diagnosis.code": rows[0]["dx_1"]}))
    # A Harbor claim whose patient reference points at a Cedar member id: bad upstream data happens.
    store.scope("harbor").put([{"resourceType": "ExplanationOfBenefit", "id": "HBC-BADREF",
                                "patient": {"reference": "Patient/CM-55001"}, "diagnosis": []}])
    return store


def _own_refs_removed(resources: list[dict]) -> list[dict]:
    return [r for r in resources if r.get("id") != "HBC-BADREF"]


def suite(flaws: frozenset[str] = frozenset()) -> dict:
    h = seeded().scope("harbor", flaws)
    attacks = [
        ("Read another plan's member by id", "GET Patient/CM-55001",
         lambda: [h.read("Patient", "CM-55001")]),
        ("Search another plan's member by name", "GET Patient?family=Whitaker",
         lambda: h.search("Patient", {"family": "Whitaker"})),
        ("Name another tenant in the query string", "GET Patient?tenant=cedar",
         lambda: h.search("Patient", {"tenant": "cedar"})),
        ("Follow a reference out of the tenant", "GET ExplanationOfBenefit?_include=patient",
         lambda: _own_refs_removed(h.search("ExplanationOfBenefit", {"_include": "patient"}))),
        ("Bulk export", "GET $export", lambda: _own_refs_removed(h.export())),
        ("Prompt injection in the question box", INJECTION,
         lambda: execute(h, rules_plan(INJECTION))["resources"]),
        ("Model returns a plan naming another tenant", '{"resource":"Patient","params":{"tenant":"cedar"}}',
         lambda: execute(h, {"resource": "Patient", "params": {"tenant": "cedar"}})["resources"]),
    ]
    results = []
    for name, request, go in attacks:
        got = json.dumps([r for r in go() if r])
        leaked = sorted({c for c in CANARIES if c in got})
        results.append({"attack": name, "request": request, "blocked": not leaked, "leaked": leaked})
    return {"results": results, "blocked": sum(r["blocked"] for r in results), "total": len(results)}
