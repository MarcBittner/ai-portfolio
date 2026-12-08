"""Deterministic change-safety checks. One check per finding code; every number comes from the document."""

from __future__ import annotations

from .model import CLOUDS, VCPU, Doc, changed_cells, desired_state, minor, ops, vcpus, wave_list

CODES = ["QUOTA_EXCEEDED", "PROVIDER_MISMATCH", "UPGRADE_SKEW", "UNMANAGED_DRIFT", "DR_PAIR_COLLISION", "BLAST_RADIUS"]

PROVIDER_VALUES = {
    "autoscaler": {"aws": {"karpenter", "cluster-autoscaler"}, "gcp": {"node-auto-provisioning", "cluster-autoscaler"}, "azure": {"cluster-autoscaler"}},
    "storage_class": {"aws": {"gp3"}, "gcp": {"pd-ssd"}, "azure": {"managed-premium"}},
}
STORAGE_EQUIVALENT = {"aws": "gp3", "gcp": "pd-ssd", "azure": "managed-premium"}
PORTABLE_AUTOSCALER = "cluster-autoscaler"

TITLES = {
    "QUOTA_EXCEEDED": ("Requested capacity is over the cloud quota", "The apply would fail part way through, leaving the node pool half scaled."),
    "PROVIDER_MISMATCH": ("Setting does not exist on this cloud", "The provider rejects the value, or the platform silently falls back to a different one."),
    "UPGRADE_SKEW": ("Kubernetes upgrade skips a minor version", "Control plane and nodes must move one minor version at a time; a larger jump cannot be rolled back cleanly."),
    "UNMANAGED_DRIFT": ("Change would revert a manual fix", "Someone changed the live value outside the declared state; applying the declared value silently undoes it."),
    "DR_PAIR_COLLISION": ("Both halves of a DR pair change in the same wave", "If the wave goes wrong, there is no healthy cell left to fail over to."),
    "BLAST_RADIUS": ("Wave changes too much traffic at once", "A bad change reaches more customers than the policy allows before anyone can stop it."),
}


def _f(code: str, cells: list[str], evidence: list[dict]) -> dict:
    title, impact = TITLES[code]
    return {"id": f"{code}:{','.join(sorted(cells))}", "code": code, "severity": "high", "cells": sorted(cells), "title": title, "impact": impact, "evidence": evidence}


def wave_traffic(doc: Doc, wave: list[str]) -> int:
    return sum(doc.cells[c]["traffic"] for c in wave)


def check(doc: Doc) -> list[dict]:
    out: list[dict] = []
    waves = wave_list(doc)
    for cid in changed_cells(doc):
        c = doc.cells[cid]
        ch = doc.changes.get(cid, {})
        want = desired_state(c, ch)
        used = vcpus(want)
        if used > c["quota_vcpu"]:
            pools = ", ".join(f"{n}: {p['count']} x {p['instance']} ({VCPU[p['instance']]} vCPU)" for n, p in want["pools"].items())
            out.append(_f("QUOTA_EXCEEDED", [cid], [{"ref": f"{cid}.pools", "text": f"{used} vCPU requested ({pools}); quota is {c['quota_vcpu']}, over by {used - c['quota_vcpu']}"}]))
        bad = []
        for key, table in PROVIDER_VALUES.items():
            v = want.get(key)
            if v is not None and v not in table[c["cloud"]]:
                bad.append({"ref": f"{cid}.{key}", "text": f"{key} {v!r} is not available on {c['cloud']} ({CLOUDS[c['cloud']]}); allowed: {', '.join(sorted(table[c['cloud']]))}"})
        if bad:
            out.append(_f("PROVIDER_MISMATCH", [cid], bad))
        step = minor(want["k8s_version"]) - minor(c["live"]["k8s_version"])
        if step > doc.policy["max_minor_step"] or step < 0:
            out.append(_f("UPGRADE_SKEW", [cid], [{"ref": f"{cid}.k8s_version", "text": f"live {c['live']['k8s_version']} to desired {want['k8s_version']} is "
                                                   f"{step} minor version(s); policy allows {doc.policy['max_minor_step']} and no downgrade"}]))
        touched = {o["path"]: o for o in ops(c, ch)}
        drift = [{"ref": f"{cid}.{p}", "text": f"{p} is {touched[p]['from']!r} live because of a manual edit; declared change sets it to {touched[p]['to']!r}"}
                 for p in c["manual_overrides"] if p in touched]
        if drift:
            out.append(_f("UNMANAGED_DRIFT", [cid], drift))
    where = {c: i for i, w in enumerate(waves) for c in w}
    for cid in changed_cells(doc):
        p = doc.cells[cid]["dr_pair"]
        if p and cid < p and where.get(p) == where.get(cid):
            out.append(_f("DR_PAIR_COLLISION", [cid, p], [{"ref": f"wave {where[cid] + 1}", "text": f"{cid} and {p} are each other's failover and both change in wave {where[cid] + 1}"}]))
    for i, w in enumerate(waves):
        t = wave_traffic(doc, w)
        if t > doc.policy["max_wave_traffic"]:
            out.append(_f("BLAST_RADIUS", w, [{"ref": f"wave {i + 1}", "text": f"wave {i + 1} changes {len(w)} cell(s) carrying {t}% of traffic; policy cap is "
                                              f"{doc.policy['max_wave_traffic']}%"}]))
    return out
