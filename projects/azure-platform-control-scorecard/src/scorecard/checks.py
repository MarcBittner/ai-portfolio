import json

from . import sample

SLA_DAYS = {"critical": 7, "high": 30, "medium": 90, "low": 180}
PRIVILEGED = {"Owner", "Contributor", "User Access Administrator", "Role Based Access Control Administrator"}

CONTROLS = {
    "availability": ("Availability of critical services", 99.9, "SOC 2 A1.1 · NIST CSF 2.0 PR.IR-04"),
    "recovery": ("Recovery tested twice in the last 12 months", 100, "SOC 2 A1.3 · NIST CSF 2.0 RC.RP"),
    "access": ("No standing privileged access", 0, "GLBA Safeguards 16 CFR 314.4(c)(1) · SOC 2 CC6.3 · NIST CSF 2.0 PR.AA-05"),
    "findings": ("No finding past its fix deadline", 0, "GLBA Safeguards 16 CFR 314.4(d)(2) · SOC 2 CC7.1 · NIST CSF 2.0 ID.RA-01"),
    "iac": ("Infrastructure managed as code", 95, "SOC 2 CC8.1 · NIST CSF 2.0 PR.PS-01"),
    "tags": ("Resources carry the required tags", 98, "GLBA Safeguards 16 CFR 314.4(c)(2) · NIST CSF 2.0 ID.AM-01"),
}


class BadInput(ValueError):
    pass


def parse_list(text: str, field: str, key: str) -> list:
    try:
        data = json.loads(text)
    except ValueError as e:
        raise BadInput(f"{field}: not valid JSON ({e})") from None
    if not isinstance(data, list) or not data or not all(isinstance(r, dict) and isinstance(r.get(key), str) for r in data):
        raise BadInput(f'{field}: expected a non-empty JSON list of objects, each with "{key}"')
    return data


def tag_items(resources: list, required: tuple) -> tuple[float, list]:
    bad = []
    for r in resources:
        tags = r.get("tags") if isinstance(r.get("tags"), dict) else {}
        have = {str(k).lower() for k, v in tags.items() if str(v).strip()}
        missing = [t for t in required if t.lower() not in have]
        if missing:
            add = " ".join(f"{t}=<value>" for t in missing)
            bad.append({"key": "tag:" + r["id"], "name": str(r.get("name") or r["id"].split("/")[-1]), "why": "missing " + ", ".join(missing),
                        "fix": f'az tag update --resource-id "{r["id"]}" --operation Merge --tags {add}'})
    return _pct(len(resources) - len(bad), len(resources)), bad


def iac_items(resources: list, state: str) -> tuple[float, list]:
    coded = {line.strip().strip('",').lower() for line in state.splitlines() if "/subscriptions/" in line.lower()}
    if not coded:
        raise BadInput("Terraform state IDs: no line holds an Azure resource ID (one /subscriptions/... per line)")
    bad = []
    for r in resources:
        if r["id"].lower() not in coded:
            name = str(r.get("name") or r["id"].split("/")[-1])
            label = "".join(c if c.isalnum() else "_" for c in name)
            bad.append({"key": "iac:" + r["id"], "name": name, "why": "not in Terraform state",
                        "fix": f'import {{\n  to = azurerm_<type>.{label}\n  id = "{r["id"]}"\n}}\n# then: terraform plan -generate-config-out=generated.tf'})
    return _pct(len(resources) - len(bad), len(resources)), bad


def access_items(roles: list) -> list:
    bad = []
    for a in roles:
        role, who, scope = a.get("roleDefinitionName"), a["principalName"], str(a.get("scope") or "")
        if role not in PRIVILEGED:
            continue
        if a.get("principalType") == "ServicePrincipal":
            fix = f'az role assignment delete --assignee "{who}" --role "{role}" --scope "{scope}"\n# then grant the narrowest role the job needs, at resource group scope'
            why = f"a non-human identity holds {role}"
        else:
            fix = f'# 1. In PIM, make "{who}" eligible for {role} (approval, MFA, 4 hour limit)\naz role assignment delete --assignee "{who}" --role "{role}" --scope "{scope}"'
            why = f"holds {role} all the time"
        if len([p for p in scope.split("/") if p]) <= 2:
            why += ", on the whole subscription or above"
        bad.append({"key": f"access:{who}:{role}:{scope}", "name": who, "why": why, "fix": fix})
    return bad


def _pct(good: int, total: int) -> float:
    return int(1000 * good / total) / 10 if total else 100.0


def _card(cid: str, value: str, ok: bool, items: list, **extra) -> dict:
    title, _, controls = CONTROLS[cid]
    return {"id": cid, "title": title, "value": value, "ok": ok, "controls": controls, "items": items, **extra}


def inventory_cards(resources: list, roles: list | None, state: str | None, required: tuple) -> list:
    cards = []
    if roles is not None:
        bad = access_items(roles)
        cards.append(_card("access", f"{len(bad)} standing", not bad, bad, target="0"))
    if state is not None:
        pct, bad = iac_items(resources, state)
        cards.append(_card("iac", f"{pct}%", pct >= 95, bad, target="95% or more"))
    pct, bad = tag_items(resources, required)
    cards.append(_card("tags", f"{pct}%", pct >= 98, bad, target="98% or more"))
    return cards


def sample_cards(fixed: set) -> list:
    res = sample.resources()
    state = sample.state_ids()
    roles = sample.roles()
    for r in res:
        if "tag:" + r["id"] in fixed:
            r["tags"] = dict.fromkeys(sample.REQUIRED_TAGS, "set")
        if "iac:" + r["id"] in fixed:
            state.append(r["id"])
    roles = [a for a in roles if f"access:{a['principalName']}:{a['roleDefinitionName']}:{a['scope']}" not in fixed]

    month = 30 * 24 * 60
    down = [(name, 0 if "up:" + name in fixed else mins) for name, mins in sample.DOWNTIME]
    worst = min(100 * (month - m) / month for _, m in down)
    up = [{"key": "up:" + n, "name": n, "why": f"{100 * (month - m) / month:.3f}%: {m} minutes down in 30 days, {int(month * 0.001)} allowed",
           "fix": "Add a health probe and an alert at 2 failed checks; run two instances in two zones; write the restart step in the runbook.", "done_label": "Show a month without this outage"}
          for n, m in down if m > month * 0.001]

    dr = []
    for name, age, took, target in sample.DR_TESTS:
        if "dr:" + name in fixed:
            continue
        why = "never tested" if age is None else f"last test {age} days ago" + (f", took {took} min against {target}" if took > target else "")
        if age is None or age > 182 or took > target:
            dr.append({"key": "dr:" + name, "name": name, "why": why, "fix": "Restore into an isolated resource group, check row counts, time it, keep the log as evidence. Book the next test 6 months out.",
                       "done_label": "Record a passing test today"})

    findings = [{"key": "finding:" + title, "name": title, "why": f"{sev}, open {age} days, deadline {SLA_DAYS[sev]}", "fix": fix}
                for title, sev, age, _, fix in sample.FINDINGS if age > SLA_DAYS[sev] and "finding:" + title not in fixed]

    return [_card("availability", f"{int(worst * 1000) / 1000}%", not up, up, target="99.9% or more (lowest service)"),
            _card("recovery", f"{len(sample.DR_TESTS) - len(dr)} of {len(sample.DR_TESTS)}", not dr, dr, target="every system, on time"),
            *inventory_cards(res, roles, "\n".join(state), sample.REQUIRED_TAGS)[:1],
            _card("findings", f"{len(findings)} overdue", not findings, findings, target="0"),
            *inventory_cards(res, None, "\n".join(state), sample.REQUIRED_TAGS)]


def savings(fixed: set) -> list:
    return [{"name": n, "usd": usd, "why": why} for n, (usd, why) in sample.MONTHLY_SAVINGS.items() if "save:" + n not in fixed]


def evidence(cards: list, source: str, today: str) -> str:
    out = [f"# Platform control evidence, {today}", "", f"Source: {source}. Control references are a starting map, to be confirmed with the auditor.", ""]
    for c in cards:
        out += [f"## {c['title']}", "", f"- Result: {'MEETS TARGET' if c['ok'] else 'GAP'} ({c['value']}, target {c['target']})", f"- Supports: {c['controls']}"]
        out += [f"- Open: {i['name']}: {i['why']}" for i in c["items"]]
        out.append("")
    return "\n".join(out)
