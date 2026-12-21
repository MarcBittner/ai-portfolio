"""Run the warehouse desk: deterministic checks decide, the model only picks a governed metric."""

from __future__ import annotations

import re

from . import domain, llm, warehouse

SCENARIOS_BY_ID = {s["id"]: s for s in domain.SCENARIOS}
METRICS_BY_ID = {m["id"]: m for m in domain.METRICS}


def parse_answer(text: str) -> dict:
    out = {"metric": "", "note": ""}
    key = ""
    for line in text.replace("**", "").splitlines():
        m = re.match(r"\s*(METRIC|NOTE)\s*:\s*(.*)", line, re.IGNORECASE)
        if m:
            key = m.group(1).lower()
            out[key] = m.group(2)
        elif key:
            out[key] += " " + line.strip()
    return {k: v.strip() for k, v in out.items()}


def fallback_metric(question: str) -> tuple[str | None, int]:
    q = question.lower()
    best_id, best_score = None, 0
    for metric in domain.METRICS:
        score = sum(q.count(word) for word in domain.METRIC_KEYWORDS.get(metric["id"], []))
        if score > best_score:
            best_id, best_score = metric["id"], score
    return best_id, best_score


def _metric_prompt() -> str:
    lines = [f"- {m['id']}: {m['name']} - {m['definition']}" for m in domain.METRICS]
    return "Governed metrics (use only these ids):\n" + "\n".join(lines)


def validate_metric_definitions() -> list[str]:
    problems = []
    seen: set[str] = set()
    known_tables = (set(domain.RAW_DDL) | {m["name"] for m in domain.MODELS})
    for m in domain.METRICS:
        mid = m.get("id", "")
        if not mid or mid in seen:
            problems.append(f"duplicate or empty metric id: {mid!r}")
        seen.add(mid)
        for field in ("name", "definition", "owner", "unit", "source", "sql", "version"):
            if not str(m.get(field, "")).strip():
                problems.append(f"{mid}: empty {field}")
        sql = m.get("sql", "").strip()
        if not sql.upper().startswith("SELECT") or ";" in sql.rstrip(";"):
            problems.append(f"{mid}: SQL must be a single read-only SELECT")
        if m.get("source") not in known_tables:
            problems.append(f"{mid}: source {m.get('source')!r} is not a warehouse table")
    return problems


def ask(question: str, visitor: str = "", wm: warehouse.Warehouse | None = None,
        use_llm: bool = True) -> dict:
    own = wm is None
    if own:
        wm = warehouse.Warehouse(False)
    try:
        values = wm.metric_values()
        lineage = {m["id"]: wm.metric_lineage(m["source"]) for m in domain.METRICS}
    finally:
        if own:
            wm.close()
    ai = {"available": False}
    rejected: list[str] = []
    metric_id: str | None = None
    note = ""
    if use_llm:
        try:
            reply = llm.chat(domain.SYSTEM, _metric_prompt() + f"\n\nQuestion: {question}",
                             visitor=visitor, max_tokens=domain.MAX_TOKENS)
            parsed = parse_answer(reply["text"])
            proposed = parsed["metric"].strip(" `'\".:;").lower()
            ai = {"available": True, "tier": reply["tier"], "model": reply["model"],
                  "label": reply["label"], "proposed": proposed}
            note = parsed["note"]
            if proposed in METRICS_BY_ID:
                metric_id = proposed
            elif proposed:
                rejected.append(proposed)
        except llm.GatewayUnavailable as exc:
            ai = {"available": False, "reason": str(exc)[:160]}
    source_kind = "model"
    if metric_id is None:
        metric_id, score = fallback_metric(question)
        source_kind = "rule match"
        if rejected:
            source_kind = "rule match (model answer rejected)"
        if ai.get("available"):
            note = ("The model named a metric that is not in the governed catalog; "
                    "the rule matcher chose the governed metric.")
        elif not use_llm:
            note = "Rule matcher used for the offline evaluation."
        else:
            note = "Rule matcher used because no model answered."
        if metric_id is None:
            return {"question": question, "metric_id": None, "value": None,
                    "message": "No governed metric matches that question.",
                    "source_kind": source_kind, "ai": ai, "rejected": rejected, "note": note,
                    "score": score}
    metric = METRICS_BY_ID[metric_id]
    value = values[metric_id]
    return {
        "question": question, "metric_id": metric_id, "name": metric["name"],
        "value": value, "unit": metric["unit"], "definition": metric["definition"],
        "sql": metric["sql"], "source": metric["source"], "owner": metric["owner"],
        "version": metric["version"], "lineage": lineage[metric_id],
        "source_kind": source_kind, "ai": ai, "rejected": rejected,
        "note": note or f"Governed metric {metric['name']} ({metric['version']}) from "
                        f"{metric['source']}.",
    }


def run(scenario: str | dict, visitor: str = "", question: str = "",
        use_llm: bool = True) -> dict:
    scn = SCENARIOS_BY_ID[scenario] if isinstance(scenario, str) else scenario
    roles = domain.roles_with_overrides(scn["policy_overrides"])
    findings_before = domain.policy_findings(roles)
    applied: list[str] = []
    if findings_before:
        applied = sorted({f["code"] for f in findings_before})
        roles = domain.clean_roles()
    findings_after = domain.policy_findings(roles)

    wm = warehouse.Warehouse(drift=scn["drift"])
    try:
        build = wm.build_summary()
        models = [{
            "name": m["name"], "layer": m["layer"], "version": m["version"],
            "description": m["description"], "depends_on": m["depends_on"],
            "rows": wm.model_rows[m["name"]],
        } for m in domain.MODELS]
        sources = []
        for s in domain.SOURCES:
            item = dict(s)
            item["rows"] = wm.ingest_counts[s["table"]]
            item["quarantined"] = (
                len(wm.quarantined) if s["table"] == "raw_inbound_planogram_feed" else 0
            )
            sources.append(item)
        feeds = wm.registry()
        failed_before = sum(1 for t in wm.tests_before if t["status"] == "fail")
        failed_after = sum(1 for t in wm.tests_after if t["status"] == "fail")
        access_checks = [wm.access_check(roles, c["role"], c["table"])
                         for c in domain.ACCESS_CHECKS]
        queries = list(domain.QUERIES) + list(scn["extra_queries"])
        cost = warehouse.estimate_queries(queries, build)
        extracts = [wm.extract(client_id) for client_id in ("client-a", "client-b")]
        metric_values = wm.metric_values()
        metric_lineage = {m["id"]: wm.metric_lineage(m["source"]) for m in domain.METRICS}
        answer = ask(question or scn["question"], visitor, wm=wm, use_llm=use_llm)
        quarantined = list(wm.quarantined)
        tests_before = list(wm.tests_before)
        tests_after = list(wm.tests_after)
    finally:
        wm.close()

    cost_ok = cost["within_budget"] and all(
        q["decision"] == "allow" or (q["rewrite"] and q["rewrite"]["within_cap"])
        for q in cost["queries"]
    )
    gate = "pass" if (failed_after == 0 and not findings_after and cost_ok) else "fail"
    return {
        "scenario": {"id": scn["id"], "title": scn["title"], "why": scn["why"]},
        "gate": gate,
        "ingest": {"sources": sources, "feeds": feeds},
        "models": models,
        "build": build,
        "tests": {
            "before": tests_before, "after": tests_after,
            "failed_before": failed_before, "failed_after": failed_after,
            "total": len(domain.TESTS),
        },
        "quarantined": quarantined,
        "feeds": {"inbound": feeds, "outbound": extracts},
        "access": {
            "findings_before": findings_before, "findings_after": findings_after,
            "applied": applied, "checks": access_checks,
        },
        "cost": cost,
        "metrics": {
            "catalog": domain.METRICS, "values": metric_values, "lineage": metric_lineage,
        },
        "answer": answer,
    }


def evaluate() -> dict:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    for scn in domain.SCENARIOS:
        res = run(scn["id"], use_llm=False)
        exp = scn["expect"]
        sid = scn["id"]
        add(f"{sid}: pipeline gate is pass", res["gate"] == "pass",
            f"gate={res['gate']} tests_failed={res['tests']['failed_after']}")
        add(f"{sid}: failures caught before remediation",
            res["tests"]["failed_before"] == exp["tests_failed_before"]
            and len(res["quarantined"]) == exp["quarantined"]
            and len(res["access"]["findings_before"]) == exp["policy_findings_before"]
            and res["cost"]["blocked"] == exp["blocked_queries"],
            f"tests {res['tests']['failed_before']}/{exp['tests_failed_before']}, "
            f"quarantined {len(res['quarantined'])}/{exp['quarantined']}, "
            f"policy {len(res['access']['findings_before'])}/{exp['policy_findings_before']}, "
            f"blocked {res['cost']['blocked']}/{exp['blocked_queries']}")
        if sid == "feed-drift":
            add("feed-drift: rerun is clean after quarantine",
                res["tests"]["failed_after"] == 0 and len(res["quarantined"]) == 3,
                f"failed_after={res['tests']['failed_after']}")
        if sid == "access-regression":
            add("access-regression: policy fixed back to least privilege",
                len(res["access"]["findings_after"]) == 0 and bool(res["access"]["applied"]),
                f"applied={res['access']['applied']}")
        if sid == "cost-runaway":
            blocked = [q for q in res["cost"]["queries"] if q["decision"] == "block"]
            add("cost-runaway: blocked query has an in-cap rewrite",
                len(blocked) == 1 and bool(blocked[0]["rewrite"])
                and blocked[0]["rewrite"]["within_cap"],
                f"blocked={len(blocked)}")
        if sid == "clean":
            extracts = res["feeds"]["outbound"]
            ok = all(
                e["row_count"] == 2 and len(e["sha256"]) == 64
                and all(r["trace"]["sample_scan_ids"]
                        and r["trace"]["source_batch_ids"] for r in e["rows"])
                for e in extracts
            )
            add("clean: outbound extracts carry lineage and checksum", ok,
                f"extracts={len(extracts)}")

    wm = warehouse.Warehouse(False)
    try:
        values = wm.metric_values()
        mismatched = [
            f"{mid}={values.get(mid)} (want {want})"
            for mid, want in domain.EXPECTED_METRICS.items()
            if abs(float(values.get(mid, -1)) - want) > 1e-6
        ]
        add("metric values match the labelled sample data", not mismatched,
            "; ".join(mismatched))
        problems = validate_metric_definitions()
        add("metric definitions are complete and read-only", not problems,
            "; ".join(problems))
        check_roles = domain.clean_roles()
        masked = wm.access_check(check_roles, "bi_analyst", "mart_ops_directory")
        scoped = wm.access_check(check_roles, "client_reader", "mart_client_reporting")
        denied = wm.access_check(check_roles, "client_reader", "raw_postgres_shelf_scans")
        open_mart = wm.access_check(check_roles, "bi_analyst", "mart_client_reporting")
        masked_ok = (
            masked["decision"] == "allowed" and "manager_email" in masked["columns_masked"]
            and all("***@" in str(r.get("manager_email", "")) for r in masked["preview_rows"])
        )
        scoped_ok = (
            scoped["decision"] == "allowed" and scoped["total_rows"] == 2
            and scoped["row_filter"] == "client_id = 'client-a'"
            and all(r["client_id"] == "client-a" for r in scoped["preview_rows"])
        )
        denied_ok = denied["decision"] == "denied"
        open_ok = open_mart["decision"] == "allowed" and open_mart["total_rows"] == 4
        add("role policy masks PII and scopes client readers", masked_ok and scoped_ok
            and denied_ok and open_ok,
            f"masked={masked_ok} scoped={scoped_ok} denied={denied_ok} mart={open_ok}")
    finally:
        wm.close()

    routing_bad = []
    for question, want in domain.EXPECTED_QUESTIONS:
        got, _ = fallback_metric(question)
        if got != want:
            routing_bad.append(f"{question!r} -> {got} (want {want})")
    add("rule matcher routes sample questions to governed metrics", not routing_bad,
        "; ".join(routing_bad))

    passed = sum(1 for c in checks if c["ok"])
    return {
        "scenarios": len(domain.SCENARIOS),
        "checks": checks,
        "passed": passed,
        "total": len(checks),
        "gate": "pass" if passed == len(checks) else "fail",
    }
