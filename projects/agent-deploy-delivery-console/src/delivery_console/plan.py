"""Plan: tasks with owners and risks, every one carrying its source."""
from __future__ import annotations

from typing import Any


def build(f: dict[str, Any]) -> dict[str, Any]:
    n, r = f["notes"], f["repo"]
    tasks = [
        {"title": f"Containerize the {r.get('stack', '?')} service on port {f['port']}", "owner": "agent",
         "sources": [r.get("port", {}).get("file", "")]},
        {"title": f"Write ECS Fargate infrastructure in {f['region']}", "owner": "agent",
         "sources": [n["region"]["source"]] if "region" in n else []},
        {"title": "Write the pipeline: plan, then gated apply", "owner": "agent", "sources": []},
        {"title": "Review every artefact against the checklist", "owner": "engineer", "sources": []},
        {"title": "Run post-deploy smoke checks", "owner": "agent", "sources": []},
    ]
    if f["approval_required"]:
        tasks.append({"title": "Approve the production apply", "owner": "customer",
                      "sources": [n["approval"]["source"]]})
    risks: list[dict[str, Any]] = []
    if r["secret_envs"]:
        names = ", ".join(e["name"] for e in r["secret_envs"])
        risks.append({"text": f"Secrets ({names}) must come from the secrets manager, never plain environment",
                      "severity": "medium", "quote": f"{r['secret_envs'][0]['file']}:{r['secret_envs'][0]['line']}",
                      "sources": [f"{e['file']}:{e['line']}" for e in r["secret_envs"]]})
    if "private_registry" in r:
        pr = r["private_registry"]
        risks.append({"text": f"The build needs credentials for the private registry {pr['host']}; a plain build will fail "
                              "and the token must stay out of image layers", "severity": "high",
                      "quote": n.get("no_token_in_layer", {}).get("quote", ""),
                      "sources": [f"{pr['file']}:{pr['line']}"] + [n["no_token_in_layer"]["source"]
                                                                   if "no_token_in_layer" in n else ""]})
    chp = n.get("customer_health_path")
    if chp and chp["value"] not in {x["path"] for x in r["routes"]}:
        h = r["health"]
        risks.append({"text": f"The customer's shared target group probes {chp['value']} but the app serves "
                              f"{h['path'] if h else 'no health route'}: the deploy will report unhealthy",
                      "severity": "high", "quote": chp["quote"],
                      "sources": [chp["source"]] + ([f"{h['file']}:{h['line']}"] if h else [])})
    if "region" in n and n["region"]["value"].startswith("eu-"):
        risks.append({"text": f"Data residency fixes the region to {n['region']['value']}", "severity": "medium",
                      "quote": n["region"]["quote"], "sources": [n["region"]["source"]]})
    if f["approval_required"]:
        risks.append({"text": "Production apply waits for the customer's approval", "severity": "low",
                      "quote": n["approval"]["quote"], "sources": [n["approval"]["source"]]})
    for t in tasks:
        t["sources"] = [s for s in t["sources"] if s]
    for x in risks:
        x["sources"] = [s for s in x["sources"] if s]
    return {"tasks": tasks, "risks": risks}
