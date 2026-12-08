"""Architecture decision record: code writes the decision and numbers, the model writes the
rationale and risks, and its text is rejected if it cites a number or tenant the code did
not compute."""

from __future__ import annotations

import copy
import re

from clusterplan import llm
from clusterplan.data import Tenant
from clusterplan.model import host_load, monthly_cost, recommend

SYSTEM = ("You are a staff Kubernetes platform engineer. Use only the facts given. "
          "Do not invent numbers or tenant names. Be terse.")


def target_state(tenants: list[Tenant]) -> list[Tenant]:
    out = copy.deepcopy(tenants)
    for t in out:
        t.model = recommend(t)
    return out


def facts(tenants: list[Tenant]) -> dict:
    now, target = host_load(tenants), host_load(target_state(tenants))
    return {"now": now, "target": target,
            "moves": [(t.name, t.model, recommend(t)) for t in tenants
                      if t.model != recommend(t)]}


def decision_table(tenants: list[Tenant]) -> list[dict]:
    return [{"tenant": t.name, "from": t.model, "to": recommend(t),
             "cost_month": monthly_cost(recommend(t), t.qps)} for t in tenants]


def prompt_text(f: dict) -> str:
    moves = "; ".join(f"{n}: {a} -> {b}" for n, a, b in f["moves"])
    return (f"Shared GPU cluster, {f['now']['total_pods']} pods. Host API load "
            f"{f['now']['host_qps']:.0f} qps of {f['now']['qps_capacity']}; after the plan "
            f"{f['target']['host_qps']:.0f} qps. etcd {f['now']['etcd_mib']:.0f} MiB of "
            f"{f['now']['etcd_quota_mib']}; after the plan {f['target']['etcd_mib']:.0f} MiB. "
            f"Control-plane cost ${f['now']['control_plane_cost_month']:.2f} to "
            f"${f['target']['control_plane_cost_month']:.2f} a month. "
            f"Moves: {moves}. Control-plane cost goes up, not down. Write 2 sentences of "
            f"rationale about load and etcd. Then 3 one-line risks starting with '- ': "
            f"hosted control plane upgrade work; virtual clusters sharing host nodes; "
            f"disruption while tenants move.")


def offline_text(f: dict) -> str:
    n, t = f["now"], f["target"]
    return (f"Rationale: host API load falls from {n['host_qps']:.0f} to {t['host_qps']:.0f} qps "
            f"and etcd from {n['etcd_mib']:.0f} to {t['etcd_mib']:.0f} MiB once tenants with "
            f"cluster-scoped needs or heavy API use leave the shared control plane. "
            f"Control-plane cost rises from ${n['control_plane_cost_month']:.2f} to "
            f"${t['control_plane_cost_month']:.2f} a month.\n"
            "- Hosted control planes add per-tenant upgrade and certificate lifecycle work.\n"
            "- Virtual clusters still share host nodes, CNI and the host API server through "
            "the syncer.\n"
            "- Moving a tenant is disruptive: schedule it per change, behind approval.")


_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def grounded(text: str, prompt: str, tenants: list[Tenant]) -> tuple[bool, str]:
    body = re.sub(r"(?m)^\s*\d+[.)]\s*", "", text).lower()
    allowed = {x.replace(",", "") for x in _NUM.findall(prompt)}
    for x in _NUM.findall(body):
        if x.replace(",", "") not in allowed:
            return False, f"cites {x}, which the planner did not compute"
    known = {t.name for t in tenants}
    firsts = {t.name.split("-")[0] for t in tenants}
    for w in re.findall(r"\b[a-z]+(?:-[a-z]+)+\b", body):
        if w.split("-")[0] in firsts and w not in known:
            return False, f"names unknown tenant {w}"
    if re.search(r"cost[^.\n]*(drop|fall|decreas|reduc|lower)", body):
        return False, "says cost falls, the planner computed that it rises"
    if len(body) < 60:
        return False, "answer too short"
    return True, "ok"


def draft(tenants: list[Tenant], visitor: str = "") -> dict:
    f = facts(tenants)
    prompt = prompt_text(f)
    source = {"kind": "deterministic", "tier": "offline", "label":
              "deterministic template: no model answered" if not llm.configured()
              else "deterministic template: gateway offline tier or unreachable", "model": ""}
    prose = offline_text(f)
    got = llm.complete(SYSTEM, prompt, visitor)
    if got:
        ok, why = grounded(got.text, prompt, tenants)
        if ok:
            prose = got.text
            label = got.label or ("free hosted model" if got.tier != "cache" else "cached answer")
            source = {"kind": "llm", "tier": got.tier, "label": label, "model": got.model}
        else:
            source = {"kind": "deterministic", "tier": got.tier, "label":
                      f"model answer rejected by the grounding check ({why}); template shown",
                      "model": got.model}
    return {"decision": decision_table(tenants), "now": f["now"], "target": f["target"],
            "prose": prose, "source": source, "grounding_prompt": prompt}
