"""Proposed fixes. Each is applied to a copy of the document and re-checked before it is called verified."""

from __future__ import annotations

import copy

from .checks import PORTABLE_AUTOSCALER, PROVIDER_VALUES, STORAGE_EQUIVALENT, check
from .model import VCPU, Doc, changed_cells, desired_state, minor, ops, vcpus


def sequence(doc: Doc) -> list[list[str]]:
    cap = doc.policy["max_wave_traffic"]
    todo = changed_cells(doc)
    waves: list[list[str]] = []
    canary = sorted(c for c in todo if doc.cells[c]["tier"] != "prod")
    if canary:
        waves.append(canary)
    first_prod = len(waves)
    for cid in sorted((c for c in todo if doc.cells[c]["tier"] == "prod"), key=lambda c: (-doc.cells[c]["traffic"], c)):
        pair = doc.cells[cid]["dr_pair"]
        for w in waves[first_prod:]:
            if sum(doc.cells[x]["traffic"] for x in w) + doc.cells[cid]["traffic"] <= cap and pair not in w:
                w.append(cid)
                break
        else:
            waves.append([cid])
    return [sorted(w) for w in waves]


def _quota(doc: Doc, cid: str) -> str:
    c = doc.cells[cid]
    want = desired_state(c, doc.changes[cid])
    excess = vcpus(want) - c["quota_vcpu"]
    name = max(want["pools"], key=lambda n: want["pools"][n]["count"] * VCPU[want["pools"][n]["instance"]])
    per = VCPU[want["pools"][name]["instance"]]
    new = want["pools"][name]["count"] - -(-excess // per)
    doc.changes[cid][f"pools.{name}.count"] = new
    return f"scale pool {name} to {new} nodes so the cell stays inside its {c['quota_vcpu']} vCPU quota"


def _provider(doc: Doc, cid: str) -> str:
    cloud = doc.cells[cid]["cloud"]
    want = desired_state(doc.cells[cid], doc.changes[cid])
    notes = []
    for key, equivalent in (("storage_class", STORAGE_EQUIVALENT[cloud]), ("autoscaler", PORTABLE_AUTOSCALER)):
        if want.get(key) is not None and want[key] not in PROVIDER_VALUES[key][cloud]:
            doc.changes[cid][key] = equivalent
            notes.append(f"{key} to {equivalent}")
    return f"use the {CLOUD_NAME[cloud]} equivalent: " + ", ".join(notes)


CLOUD_NAME = {"aws": "AWS", "gcp": "GCP", "azure": "Azure"}


def _skew(doc: Doc, cid: str) -> str:
    live = doc.cells[cid]["live"]["k8s_version"]
    want = doc.changes[cid]["k8s_version"]
    if minor(want) < minor(live):
        del doc.changes[cid]["k8s_version"]
        return f"drop the downgrade to {want}: control planes cannot be rolled back, keep {live}"
    nxt = f"{live.split('.')[0]}.{int(live.split('.')[1]) + 1}"
    doc.changes[cid]["k8s_version"] = nxt
    return f"upgrade to {nxt} now and schedule the step to {want} as a separate change after the wave is healthy"


def _drift(doc: Doc, cid: str) -> str:
    gone = [p for p in doc.cells[cid]["manual_overrides"] if p in doc.changes[cid]]
    for p in gone:
        del doc.changes[cid][p]
    return "keep the live value for " + ", ".join(gone) + " and record it in the declared state before the next change"


def apply_fix(doc: Doc, finding: dict) -> tuple[Doc, str]:
    d = copy.deepcopy(doc)
    code, cid = finding["code"], finding["cells"][0]
    if code == "QUOTA_EXCEEDED":
        return d, _quota(d, cid)
    if code == "PROVIDER_MISMATCH":
        return d, _provider(d, cid)
    if code == "UPGRADE_SKEW":
        return d, _skew(d, cid)
    if code == "UNMANAGED_DRIFT":
        return d, _drift(d, cid)
    d.waves = sequence(d)
    return d, f"re-sequence into {len(d.waves)} waves: non-production first, at most {d.policy['max_wave_traffic']}% of traffic per wave, never both halves of a DR pair together"


def _prune(doc: Doc) -> None:
    for cid in list(doc.changes):
        if not ops(doc.cells[cid], doc.changes[cid]):
            doc.changes[cid] = {}
    if doc.waves is not None:
        doc.waves = [w for w in ([c for c in w if c in set(changed_cells(doc))] for w in doc.waves) if w]


def fix_all(doc: Doc, findings: list[dict]) -> Doc:
    d = copy.deepcopy(doc)
    for f in findings:
        if f["code"] not in {"DR_PAIR_COLLISION", "BLAST_RADIUS"}:
            d, _ = apply_fix(d, f)
    _prune(d)
    if any(f["code"] in {"DR_PAIR_COLLISION", "BLAST_RADIUS"} for f in findings):
        d.waves = sequence(d)
    return d


def verify_each(doc: Doc, findings: list[dict]) -> list[dict]:
    before = {f["id"] for f in findings}
    res = []
    for f in findings:
        fixed, summary = apply_fix(doc, f)
        _prune(fixed)
        if f["code"] in {"DR_PAIR_COLLISION", "BLAST_RADIUS"}:
            fixed.waves = sequence(fixed)
        after = {x["id"] for x in check(fixed)}
        res.append({"summary": summary, "verified": f["id"] not in after and after <= before})
    return res
