"""Deterministic decisions. The model never touches anything in this file."""

from __future__ import annotations

import json

from .extract import extract, names

DEFAULT_WEEKS = 12
FOCUS = 0.7
EFFORT = {
    "foundations": 2.0, "web": 3.0, "mobile": 4.0, "iot": 5.0, "ai": 3.0, "tenancy": 1.0,
    "soc2": 2.0, "hipaa": 3.0, "pci": 1.0, "gdpr": 1.0, "ferpa": 1.0,
}
DEFERRABLE = ["mobile", "gdpr", "soc2", "ai"]
PHASE_SHARE = [("Foundations and a thin vertical slice", 0.3),
               ("Core features", 0.45),
               ("Hardening, compliance evidence, launch", 0.25)]
PHASE_OF = {"foundations": 0, "web": 0, "iot": 0, "mobile": 1, "ai": 1, "tenancy": 1,
            "soc2": 2, "hipaa": 2, "pci": 2, "gdpr": 2, "ferpa": 2}
LABEL = {
    "foundations": "Repo, CI, AWS account, auth, audit log", "web": "React web app",
    "mobile": "Mobile app (React Native, shared TypeScript types)", "iot": "Device ingestion over MQTT",
    "ai": "AI feature behind an eval gate and human review", "tenancy": "Tenant isolation and its tests",
    "soc2": "SOC 2 evidence collection", "hipaa": "HIPAA controls and BAAs", "pci": "Hosted payment fields",
    "gdpr": "Data export and delete", "ferpa": "FERPA access controls",
}


def build_context(facts: dict) -> dict:
    plats = names(facts, "platforms")
    comp = names(facts, "compliance")
    data = names(facts, "data")
    if "payments" in data and "pci" not in comp:
        comp = comp | {"pci"}
    return {
        "plats": plats or {"web"},
        "assumed_web": not plats,
        "comp": comp,
        "data": data,
        "ai": facts["ai"] is not None,
        "tenant": facts["multi_tenant"] is not None,
        "weeks": facts["deadline_weeks"]["value"] if facts["deadline_weeks"] else DEFAULT_WEEKS,
        "weeks_assumed": facts["deadline_weeks"] is None,
        "team": facts["team"]["value"] if facts["team"] else 3,
        "team_assumed": facts["team"] is None,
        "scale": facts["scale"]["value"] if facts["scale"] else 0,
        "scale_unit": facts["scale"]["unit"] if facts["scale"] else "",
    }


def stack(c: dict) -> dict:
    s = {
        "frontend": "React + TypeScript (Vite)",
        "backend": "TypeScript on Node, one modular service (Fastify)",
        "database": "Postgres on RDS",
        "cloud": "AWS: ECS Fargate behind an ALB, Terraform",
    }
    if "mobile" in c["plats"]:
        s["mobile"] = "React Native (Expo), shared TypeScript types with the API"
    if "iot" in c["plats"]:
        s["iot"] = "AWS IoT Core (MQTT, per-device certificates)"
        s["readings"] = (
            "Postgres partitioned by day" if c["scale"] < 20000
            else "Amazon Timestream for readings, Postgres for everything else"
        )
    if c["ai"]:
        s["ai"] = "One service boundary around the model, schema-checked output, eval gate in CI"
    return s


def adrs(facts: dict, c: dict, deferred: set[str]) -> list[dict]:
    st = stack(c)
    ev = lambda *keys: [q for k in keys if k for q in [k.get("quote")] if q]  # noqa: E731
    out = [{
        "id": "ADR-1", "title": "Core stack",
        "decision": "; ".join(f"{k}: {v}" for k, v in st.items() if k != "ai"),
        "rationale": [
            "TypeScript end to end keeps one language across web, API and mobile for a small team.",
            "Postgres covers relational data, JSON and row-level security without a second datastore.",
        ] + (["Device volume is above what one Postgres table should hold, so readings go to Timestream."]
             if c["scale"] >= 20000 and "iot" in c["plats"] else []),
        "alternatives": ["Python/Django backend: faster for data work, splits the team across two languages.",
                         "Serverless-only (Lambda + DynamoDB): cheap at idle, harder to test and to migrate."],
        "consequences": ["Everyone can work on any layer.", "Fargate has a monthly floor cost."],
        "evidence": ev(facts["deadline_weeks"], facts["team"]),
    }, {
        "id": "ADR-2", "title": "Shape of the system",
        "decision": "One deployable modular service with clear module boundaries; split only when a module needs its own scaling or team.",
        "rationale": [f"{c['team']} engineers cannot afford the operations load of several services.",
                      "Module boundaries are enforced by lint rules, so a later split is a move, not a rewrite."],
        "alternatives": ["Microservices from day one: more moving parts than the team can run."],
        "consequences": ["A single deploy and one place to read logs.", "A noisy module can slow the others until it is split."],
        "evidence": ev(facts["team"]),
    }, {
        "id": "ADR-3", "title": "Data, tenancy and audit",
        "decision": (
            "Every table carries org_id and Postgres row-level security enforces it; " if c["tenant"]
            else "Single-tenant data model; "
        ) + "all writes go through one audit log; sensitive columns are encrypted with KMS keys."
        if c["data"] else "Single-tenant data model; all writes go through one audit log.",
        "rationale": ["The database, not application code alone, enforces who can read what."
                      if c["tenant"] else "Nothing in the brief asks for tenant separation.",
                      "An audit log from day one is the cheapest evidence for any later certification."],
        "alternatives": ["Schema per tenant: strong isolation, painful migrations."] if c["tenant"] else [],
        "consequences": ["Every query needs the tenant set on the connection; a CI test proves a cross-tenant read fails."]
        if c["tenant"] else ["Adding tenancy later means a migration of every table."],
        "evidence": ev(facts["multi_tenant"], *[{"quote": d["quote"]} for d in facts["data"][:1]]),
    }]
    if c["ai"]:
        sensitive = bool(c["data"] & {"phi", "payments"})
        out.append({
            "id": "ADR-4", "title": "AI feature boundary",
            "decision": "The model drafts; code validates the draft against a schema and the source text; "
            + ("a named human approves before anything is sent or paid." if sensitive
               else "the user can edit or discard the draft.")
            + " An eval set of labelled examples gates every release.",
            "rationale": ["Output that cannot be checked by code is shown as a suggestion, never applied.",
                          "A model swap changes one module and is accepted only if the eval numbers hold."]
            + (["A model provider is used with PHI only under a signed BAA."] if "phi" in c["data"] else []),
            "alternatives": ["Fully automatic action on the model's output: faster, and one bad draft reaches a customer."],
            "consequences": ["The review step is part of the product, and is budgeted in the plan."],
            "evidence": ev(facts["ai"]),
        })
    comp = sorted(c["comp"])
    if comp:
        out.append({
            "id": f"ADR-{len(out) + 1}", "title": "Compliance path",
            "decision": "Build the controls into the first release instead of a later retrofit: "
            + ", ".join(comp) + ".",
            "rationale": [{"soc2": "SOC 2: SSO and MFA for staff, access reviews, change records, evidence kept automatically.",
                           "hipaa": "HIPAA: AWS BAA, encryption at rest and in transit, access logging, minimum necessary access.",
                           "pci": "Card data: hosted payment fields so card numbers never reach our servers (smallest PCI scope).",
                           "gdpr": "GDPR: export and delete endpoints, a record of processing.",
                           "ferpa": "FERPA: role-based access to student records."}[x] for x in comp],
            "alternatives": ["Retrofit after launch: typically costs several times more once data is in production."],
            "consequences": ["Part of the schedule goes to controls, shown as its own line in the plan."]
            + [f"{x} evidence collection is moved after launch to fit capacity; the audit log and SSO still ship first."
               for x in comp if x in deferred],
            "evidence": [f["quote"] for f in facts["compliance"]][:2],
        })
    for a in out:
        a.update(status="proposed", source="rules")
    return out


def plan(c: dict) -> dict:
    items = ["foundations"]
    if "web" in c["plats"]:
        items.append("web")
    for k in ("mobile", "iot"):
        if k in c["plats"]:
            items.append(k)
    if c["ai"]:
        items.append("ai")
    if c["tenant"]:
        items.append("tenancy")
    items += sorted(c["comp"])
    capacity = round(c["team"] * c["weeks"] * FOCUS, 1)
    total = sum(EFFORT[i] for i in items)
    keep, deferred = list(items), []
    for d in DEFERRABLE:
        if sum(EFFORT[i] for i in keep) <= capacity:
            break
        if d in keep:
            keep.remove(d)
            deferred.append(d)
    need = sum(EFFORT[i] for i in keep)
    fits = need <= capacity
    weeks = c["weeks"]
    spans = [max(1, round(weeks * s)) for _, s in PHASE_SHARE]
    spans[1] += weeks - sum(spans)
    phases, start = [], 1
    for idx, ((name, _), span) in enumerate(zip(PHASE_SHARE, spans, strict=True)):
        phases.append({
            "name": name, "weeks": f"{start}-{start + span - 1}" if span > 1 else f"{start}",
            "items": [LABEL[i] for i in keep if PHASE_OF[i] == idx],
        })
        start += span
    return {
        "weeks": weeks, "team": c["team"], "capacity_eng_weeks": capacity,
        "effort_eng_weeks": round(total, 1), "effort_after_cuts": round(need, 1),
        "fits": fits, "deferred": [{"item": d, "label": LABEL[d]} for d in deferred],
        "extra_eng_weeks_needed": 0 if fits else round(need - capacity, 1),
        "phases": phases,
        "assumptions": [x for x, on in ((f"deadline assumed {DEFAULT_WEEKS} weeks", c["weeks_assumed"]),
                                        ("team assumed 3 engineers", c["team_assumed"]),
                                        ("web app assumed (no platform stated)", c["assumed_web"])) if on],
    }


def risks(facts: dict, c: dict, p: dict) -> list[dict]:
    r: list[dict] = []

    def add(rid, title, sev, quote, fix):
        r.append({"id": rid, "title": title, "severity": sev, "quote": quote, "mitigation": fix, "source": "rules"})

    if p["deferred"] or not p["fits"]:
        cut = ", ".join(d["label"] for d in p["deferred"]) or "nothing left to cut"
        add("R-capacity", f"Scope exceeds capacity: {p['effort_eng_weeks']} engineer-weeks of work in "
            f"{p['capacity_eng_weeks']} available", "high",
            (facts["deadline_weeks"] or facts["team"] or {}).get("quote", ""),
            f"Cut first: {cut}." + ("" if p["fits"] else f" Still {p['extra_eng_weeks_needed']} engineer-weeks short: add a person or move the date."))
    elif p["effort_after_cuts"] > 0.85 * p["capacity_eng_weeks"]:
        add("R-capacity", "Plan uses more than 85% of capacity", "medium", "", "Hold a written scope line; cut the AI feature first, not the tests.")
    if "phi" in c["data"] and c["ai"]:
        add("R-phi-model", "Patient data could reach a model provider without a BAA", "high",
            facts["ai"]["quote"], "Redact before the call or use a provider under a signed BAA; log what was sent.")
    if "payments" in c["data"]:
        add("R-payments", "Payment data raises the compliance scope", "medium",
            next(d["quote"] for d in facts["data"] if d["name"] == "payments"),
            "Use hosted payment fields; never store card numbers; pay out through the bank's API.")
    if "soc2" in c["comp"] and c["weeks"] < 16:
        add("R-soc2", "SOC 2 asked for before launch with a short runway", "medium",
            next(f["quote"] for f in facts["compliance"] if f["name"] == "soc2"),
            "Start evidence collection in week 1; a Type 1 report needs controls in place, not a history.")
    if c["scale"] >= 20000 and "iot" in c["plats"]:
        per_day = c["scale"] * 1440
        add("R-fleet", f"{c['scale']:,} devices at one reading a minute is {per_day:,} rows a day", "medium",
            facts["scale"]["quote"], "Move readings to a time-series store and downsample after 30 days.")
    if c["ai"]:
        add("R-ai-quality", "AI output quality is unproven until measured", "medium", facts["ai"]["quote"],
            "Label 30 real examples in week 2 and gate releases on them.")
    if c["tenant"]:
        add("R-tenant", "One missed filter would leak one customer's data to another", "high",
            facts["multi_tenant"]["quote"], "Row-level security plus a CI test that a cross-tenant read fails.")
    if c["team"] <= 2:
        add("R-keyperson", f"Only {c['team']} engineers: one absence stops the project", "medium",
            facts["team"]["quote"] if facts["team"] else "", "Written runbooks, and every module readable by both.")
    if p["assumptions"]:
        add("R-assumed", "Some inputs were not in the brief: " + "; ".join(p["assumptions"]), "low", "",
            "Confirm these with the client in the first call.")
    return r


def checklist(c: dict) -> list[dict]:
    rows = [
        ("base", "Infrastructure as code for the AWS account (VPC, ECS service, RDS Postgres)"),
        ("base", "Deploys from main with a one-step rollback"),
        ("base", "Postgres automated backups, plus one restore drill on a copy"),
        ("base", "Error tracking and an uptime check on /health"),
        ("base", "Secrets in AWS Secrets Manager; none in the repository"),
    ]
    if "hipaa" in c["comp"]:
        rows += [("hipaa", "Sign the AWS BAA and a BAA with every vendor that sees PHI"),
                 ("hipaa", "KMS encryption on Postgres, S3 and backups"),
                 ("hipaa", "Access logging on every read of a patient record")]
    if "soc2" in c["comp"]:
        rows += [("soc2", "SSO and MFA on every staff account"), ("soc2", "Quarterly access review on the calendar")]
    if "pci" in c["comp"]:
        rows.append(("pci", "Card entry only through hosted payment fields"))
    if "gdpr" in c["comp"]:
        rows.append(("gdpr", "Data export and delete endpoints tested"))
    if "ferpa" in c["comp"]:
        rows.append(("ferpa", "Role-based access to student records tested"))
    if c["tenant"]:
        rows.append(("tenancy", "CI test: a user of org A reading org B returns nothing"))
    if "iot" in c["plats"]:
        rows += [("iot", "Per-device certificates and a revoke path"), ("iot", "Load test at 2x the target fleet")]
    if "mobile" in c["plats"]:
        rows.append(("mobile", "App store review lead time booked (allow one week)"))
    if c["ai"]:
        rows += [("ai", "Eval set of 30+ labelled examples and a release gate"),
                 ("ai", "Per-call cost and latency logging"),
                 ("ai", "Human review on AI output that touches patient or payment data" if c["data"] & {"phi", "payments"}
                  else "Users can edit or discard every AI draft")]
    return [{"id": f"C{i + 1}", "category": cat, "text": t, "done": False} for i, (cat, t) in enumerate(rows)]


def starter(c: dict) -> dict:
    sql = ["create extension if not exists pgcrypto;",
           "create table orgs (id uuid primary key default gen_random_uuid(), name text not null);",
           "create table users (id uuid primary key default gen_random_uuid(), org_id uuid not null references orgs(id), email text not null, role text not null);",
           "create table audit_log (id bigserial primary key, org_id uuid not null, actor uuid, action text not null, target text, detail jsonb, at timestamptz not null default now());"]
    if c["tenant"]:
        for t in ("users", "audit_log"):
            sql += [f"alter table {t} enable row level security;",
                    f"create policy {t}_org on {t} using (org_id = current_setting('app.org_id')::uuid);"]
    if "iot" in c["plats"] and c["scale"] < 20000:
        sql.append("create table readings (device_id uuid not null, at timestamptz not null, value real not null) partition by range (at);")
    deps = {"react": "^18", "fastify": "^4", "pg": "^8", "zod": "^3"}
    if "mobile" in c["plats"]:
        deps["expo"] = "^51"
    return {"schema.sql": "\n".join(sql) + "\n",
            "package.json": json.dumps({"name": "client-app", "private": True, "dependencies": deps}, indent=2) + "\n"}


def analyze(brief: str) -> dict:
    facts = extract(brief)
    c = build_context(facts)
    p = plan(c)
    return {"facts": facts, "adrs": adrs(facts, c, {d["item"] for d in p["deferred"]}), "plan": p, "risks": risks(facts, c, p),
            "checklist": checklist(c), "starter": starter(c), "stack": stack(c)}
