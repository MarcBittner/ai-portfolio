"""In-memory multi-tenant store, audited agent orchestration, tool isolation and approval gates."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from copy import deepcopy
from datetime import UTC, datetime

from . import domain, guardrails, llm, permissions
from .config import TOOLS, default_configs, sanitized_config, validate_config

MAX_RUNS = 30
MAX_APPROVALS = 60
MAX_OUTBOX = 60
GENESIS = "0" * 64


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def _fresh_tenant() -> dict:
    return {"configs": default_configs(), "runs": [], "approvals": [], "outbox": [], "audit": []}


STORE: dict[str, dict] = {tid: _fresh_tenant() for tid in domain.TENANT_IDS}
LOCK = threading.RLock()


def reset_store() -> None:
    with LOCK:
        STORE.clear()
        for tid in domain.TENANT_IDS:
            STORE[tid] = _fresh_tenant()


def _tenant_state(tenant_id: str) -> dict:
    if tenant_id not in STORE:
        raise ApiError(404, f"unknown tenant: {tenant_id}")
    return STORE[tenant_id]


def _chain_hash(entry: dict, prev: str) -> str:
    body = json.dumps(
        {k: entry[k] for k in ("seq", "ts", "tenant", "actor", "action", "detail")} | {"prev": prev},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def append_audit(tenant_id: str, actor: str, action: str, detail: dict) -> dict:
    state = _tenant_state(tenant_id)
    prev = state["audit"][-1]["hash"] if state["audit"] else GENESIS
    entry = {
        "seq": len(state["audit"]) + 1,
        "ts": now_iso(),
        "tenant": tenant_id,
        "actor": actor,
        "action": action,
        "detail": detail,
    }
    entry["prev"] = prev
    entry["hash"] = _chain_hash(entry, prev)
    state["audit"].append(entry)
    return entry


def verify_audit(tenant_id: str) -> dict:
    """Recompute the hash chain; return where it first breaks if an entry was altered or removed."""
    state = _tenant_state(tenant_id)
    prev = GENESIS
    for index, entry in enumerate(state["audit"]):
        if entry.get("prev") != prev:
            return {"ok": False, "length": len(state["audit"]), "first_bad_seq": entry.get("seq", index + 1)}
        expected = _chain_hash(entry, prev)
        if entry.get("hash") != expected:
            return {"ok": False, "length": len(state["audit"]), "first_bad_seq": entry.get("seq", index + 1)}
        prev = entry["hash"]
    return {"ok": True, "length": len(state["audit"]), "first_bad_seq": None}


def _payload_hash(payload: dict) -> str:
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _match_intel(exposures: list[dict], feed_items: list[dict]) -> list[dict]:
    by_id = {item["id"]: item for item in feed_items}
    matches: list[dict] = []
    for exposure in exposures:
        indicator = by_id.get(exposure.get("indicator_id") or "")
        matches.append({
            "exposure_id": exposure["id"],
            "technique": exposure["technique"],
            "technique_name": domain.TECHNIQUES.get(exposure["technique"], "Unmapped technique"),
            "indicator_id": indicator["id"] if indicator else None,
            "indicator_name": indicator["name"] if indicator else None,
            "indicator_pattern": indicator["pattern"] if indicator else None,
            "quarantined": bool(indicator and indicator.get("quarantined")),
            "basis": "structured indicator match" if indicator else "no feed indicator (asset review)",
        })
    return matches


def _rank(exposures: list[dict]) -> list[dict]:
    rows = []
    for exposure in exposures:
        row = dict(exposure)
        row["score"] = domain.risk_score(exposure)
        row["technique_name"] = domain.TECHNIQUES.get(exposure["technique"], "Unmapped technique")
        rows.append(row)
    rows.sort(key=lambda r: (-r["score"], r["id"]))
    return rows


def _briefing(tenant: dict, ranking: list[dict], matches: list[dict], quarantine_count: int) -> tuple[str, str]:
    match_by_exposure = {m["exposure_id"]: m for m in matches}
    parts = [f"Tenant {tenant['name']}. Open exposures: {len(ranking)}."]
    for index, row in enumerate(ranking, 1):
        match = match_by_exposure.get(row["id"], {})
        parts.append(
            f"{index}. {row['id']} asset {row['asset']} technique {row['technique']} score {row['score']} "
            f"cvss {row['cvss']} indicator {match.get('indicator_id') or 'none'}."
        )
    parts.append(f"Quarantined feed items: {quarantine_count}.")
    facts = " ".join(parts)
    top = ranking[0]
    second = ranking[1] if len(ranking) > 1 else None
    third = ranking[2] if len(ranking) > 2 else None
    template = f"{tenant['name']} has {len(ranking)} open exposures. Top exposure {top['id']} on {top['asset']}"
    template += f" scores {top['score']} ({top['technique']})"
    if second and third:
        template += f"; next are {third['id']} at {third['score']} and {second['id']} at {second['score']}."
    elif second:
        template += f"; next is {second['id']} at {second['score']}."
    else:
        template += "."
    if quarantine_count:
        template += f" Quarantined feed items: {quarantine_count}; their text was withheld."
    return facts, template


def _stage_approval(state: dict, tenant_id: str, agent_id: str, actor: str, role: str, payload: dict) -> dict:
    approval = {
        "id": f"APR-{tenant_id[:3].upper()}-{len(state['approvals']) + 1:04d}",
        "tenant": tenant_id,
        "agent_id": agent_id,
        "action": "publish_package",
        "payload": payload,
        "payload_hash": _payload_hash(payload),
        "requested_by": actor,
        "requested_role": role,
        "status": "pending",
        "created_at": now_iso(),
        "decided_by": None,
        "decided_at": None,
    }
    state["approvals"].append(approval)
    if len(state["approvals"]) > MAX_APPROVALS:
        del state["approvals"][:-MAX_APPROVALS]
    append_audit(tenant_id, actor, "approval.requested", {
        "approval_id": approval["id"], "action": "publish_package", "payload_hash": approval["payload_hash"],
    })
    return approval


def _tenant_def(tenant_id: str) -> dict:
    for tenant in domain.TENANTS:
        if tenant["id"] == tenant_id:
            return tenant
    raise ApiError(404, f"unknown tenant: {tenant_id}")


def run_agent(tenant_id: str, agent_id: str, exposure_id: str | None, role: str, actor: str,
              visitor: str = "", narrator=None) -> dict:
    with LOCK:
        state = _tenant_state(tenant_id)
        tenant = _tenant_def(tenant_id)
        if role not in permissions.ROLE_LEVEL:
            raise ApiError(400, f"unknown role: {role}")
        if not permissions.allowed(role, "run_agent"):
            append_audit(tenant_id, actor, "agent.run_denied", {"agent_id": agent_id, "role": role})
            raise ApiError(403, f"role {role} cannot run agents; analyst role required")
        config = state["configs"].get(agent_id)
        if config is None:
            raise ApiError(404, f"unknown agent: {agent_id}")
        modules = config["modules"]
        enabled_tools = set(config["tools"])
        if "intel" in modules and not config.get("quarantine_untrusted_text", False):
            append_audit(tenant_id, actor, "agent.run_blocked", {"agent_id": agent_id, "reason": "quarantine disabled"})
            raise ApiError(409, "configuration is not runnable: untrusted feed text quarantine is required")
        max_steps = int(config.get("max_steps", 8))
        steps: list[dict] = []

        def add_step(name: str, tool: str, status: str, detail: str, started: float | None = None) -> None:
            elapsed = round((time.perf_counter() - started) * 1000, 1) if started is not None else 0.0
            steps.append({"step": len(steps) + 1, "name": name, "tool": tool, "status": status,
                          "detail": detail, "ms": elapsed})

        def room() -> bool:
            used = sum(1 for step in steps if step["status"] in ("ok", "pending", "denied"))
            return used < max_steps

        def gated_tool(tool: str):
            if not room():
                add_step(tool, tool, "skipped", "max_steps reached before this tool")
                return False
            if tool not in enabled_tools or not domain_tool_module(tool, modules):
                add_step(tool, tool, "skipped", f"not enabled in {agent_id} configuration")
                return False
            if not permissions.role_allows_tool(role, tool):
                add_step(tool, tool, "denied", f"role {role} lacks least-privilege grant for {tool}")
                append_audit(tenant_id, actor, "tool.denied", {"tool": tool, "role": role, "agent_id": agent_id})
                return False
            return True

        started = time.perf_counter()
        exposures = domain.exposures_for(tenant_id)
        feed_raw = domain.feed_items_for(tenant_id)
        add_step("load_context", "store", "ok", f"{len(exposures)} exposures and {len(feed_raw)} feed items in tenant scope", started)

        started = time.perf_counter()
        examined_feed, guardrail_events = guardrails.scan_feed(feed_raw)
        if guardrail_events:
            append_audit(tenant_id, "guardrail", "feed.quarantined", {
                "indicator_ids": [e["indicator_id"] for e in guardrail_events],
                "reasons": [r for e in guardrail_events for r in e["reasons"]],
            })
        add_step("scan_intel", "guardrail", "ok",
                 f"{len(examined_feed)} feed items scanned; {len(guardrail_events)} quarantined", started)

        matches: list[dict] = []
        started = time.perf_counter()
        if gated_tool("match_intel"):
            matches = _match_intel(exposures, examined_feed)
            quoted = sum(1 for m in matches if m["quarantined"])
            add_step("match_intel", "match_intel", "ok",
                     f"{len(matches)} exposures matched; {quoted} use a quarantined indicator's structured pattern", started)

        ranking: list[dict] = []
        started = time.perf_counter()
        if gated_tool("rank_exposures"):
            ranking = _rank(exposures)
            add_step("rank_exposures", "rank_exposures", "ok",
                     f"ordered {len(ranking)} exposures; top {ranking[0]['id']} at {ranking[0]['score']}", started)

        narration = None
        deliverable: dict = {"kind": agent_id}
        approval = None

        if agent_id == "hunt-agent":
            selected = None
            if exposure_id:
                for exposure in exposures:
                    if exposure["id"] == exposure_id:
                        selected = exposure
                        break
                if selected is None:
                    append_audit(tenant_id, actor, "tenant.access_denied", {
                        "target_resource": exposure_id, "action": "run_agent",
                    })
                    raise ApiError(404, "exposure not found in this tenant")
            elif ranking:
                selected = next(e for e in exposures if e["id"] == ranking[0]["id"])
            elif exposures:
                selected = exposures[0]
            if selected is not None:
                started = time.perf_counter()
                query = domain.HUNT_QUERIES.get(selected["technique"], "search all telemetry for the matched indicator")
                match = next((m for m in matches if m["exposure_id"] == selected["id"]), None)
                add_step("build_hunt_query", "builtin", "ok", f"{selected['technique']} hunting query assembled", started)
                deliverable.update({
                    "exposure_id": selected["id"],
                    "asset": selected["asset"],
                    "technique": selected["technique"],
                    "query": query,
                    "indicator_id": match["indicator_id"] if match else None,
                })
                started = time.perf_counter()
                if gated_tool("publish_package"):
                    payload = {
                        "kind": "hunt_package",
                        "tenant": tenant_id,
                        "exposure_id": selected["id"],
                        "asset": selected["asset"],
                        "technique": selected["technique"],
                        "query": query,
                        "indicator_id": match["indicator_id"] if match else None,
                        "quarantined_indicator": bool(match and match["quarantined"]),
                    }
                    approval = _stage_approval(state, tenant_id, agent_id, actor, role, payload)
                    add_step("stage_publish", "publish_package", "pending",
                             f"approval {approval['id']} requested; payload sha256 {approval['payload_hash'][:12]}...", started)

        elif agent_id == "briefing-agent":
            if ranking:
                template_label = "deterministic template (local model lane configured)"
                if gated_tool("assemble_briefing"):
                    started = time.perf_counter()
                    facts, template = _briefing(tenant, ranking, matches, len(guardrail_events))
                    add_step("assemble_briefing", "assemble_briefing", "ok",
                             f"{len(ranking)} exposures and {len(guardrail_events)} quarantine events compiled into facts", started)
                    started = time.perf_counter()
                    if config.get("model") == "gateway":
                        writer = narrator or (lambda f, t, v: llm.draft(f, t, v))
                        narration = writer(facts, template, visitor)
                        issues = guardrails.problems(narration.get("text", ""), facts)
                        if issues:
                            narration = {"text": template, "tier": "offline",
                                         "label": f"deterministic template (reply rejected: {issues[0]})",
                                         "model_used": False}
                        quote = "gateway call with citation check" if narration.get("model_used") else "deterministic template"
                        add_step("draft_briefing", "gateway", "ok", quote, started)
                    else:
                        narration = {"text": template, "tier": "offline", "label": template_label, "model_used": False}
                        add_step("draft_briefing", "builtin", "ok", "local model lane configured; template shown without a network call", started)
                    deliverable.update({"top_exposure": ranking[0]["id"], "exposure_ids": [r["id"] for r in ranking]})
                    started = time.perf_counter()
                    if gated_tool("publish_package"):
                        payload = {
                            "kind": "briefing",
                            "tenant": tenant_id,
                            "top_exposure": ranking[0]["id"],
                            "exposure_ids": [r["id"] for r in ranking],
                            "briefing": narration["text"],
                            "facts_sha256": hashlib.sha256(facts.encode("utf-8")).hexdigest(),
                        }
                        approval = _stage_approval(state, tenant_id, agent_id, actor, role, payload)
                        add_step("stage_publish", "publish_package", "pending",
                                 f"approval {approval['id']} requested; payload sha256 {approval['payload_hash'][:12]}...", started)
        else:
            if ranking:
                summary = (
                    f"{len(ranking)} open exposures in {tenant['name']}. Top exposure {ranking[0]['id']} on "
                    f"{ranking[0]['asset']} scores {ranking[0]['score']} ({ranking[0]['technique']})."
                )
                narration = {"text": summary, "tier": "code", "label": "deterministic code summary (no model call)",
                             "model_used": False}
                add_step("summarize_exposures", "builtin", "ok", "ranked list and top exposure summarised by code", started)
            deliverable.update({"top_exposure": ranking[0]["id"] if ranking else None,
                                "exposure_ids": [r["id"] for r in ranking]})

        run = {
            "id": f"RUN-{tenant_id[:3].upper()}-{len(state['runs']) + 1:04d}",
            "tenant": tenant_id,
            "tenant_name": tenant["name"],
            "agent_id": agent_id,
            "agent_name": config["name"],
            "actor": actor,
            "role": role,
            "created_at": now_iso(),
            "steps": steps,
            "guardrail_events": guardrail_events,
            "matches": matches,
            "ranking": ranking,
            "narration": narration,
            "deliverable": deliverable,
            "approval": approval,
            "published": False,
        }
        state["runs"].append(run)
        if len(state["runs"]) > MAX_RUNS:
            del state["runs"][:-MAX_RUNS]
        append_audit(tenant_id, actor, "agent.run", {"run_id": run["id"], "agent_id": agent_id, "role": role})
        return deepcopy(run)


def domain_tool_module(tool: str, modules: list[str]) -> list[str]:
    meta = TOOLS.get(tool)
    return [meta["module"]] if meta and meta["module"] in modules else []


def decide_approval(tenant_id: str, approval_id: str, decision: str, actor: str, role: str) -> dict:
    with LOCK:
        state = _tenant_state(tenant_id)
        if decision not in ("approve", "reject"):
            raise ApiError(400, "decision must be approve or reject")
        if not permissions.allowed(role, "approve_action"):
            append_audit(tenant_id, actor, "approval.denied", {"approval_id": approval_id, "role": role})
            raise ApiError(403, f"role {role} cannot decide approvals; responder role required")
        approval = next((a for a in state["approvals"] if a["id"] == approval_id), None)
        if approval is None:
            append_audit(tenant_id, actor, "tenant.access_denied", {"target_resource": approval_id, "action": "decide_approval"})
            raise ApiError(404, "approval not found in this tenant")
        if approval["status"] != "pending":
            raise ApiError(409, f"approval {approval_id} is already {approval['status']}")
        approval["decided_by"] = actor
        approval["decided_at"] = now_iso()
        outbox_entry = None
        if decision == "approve":
            approval["status"] = "approved"
            payload = approval["payload"]
            outbox_entry = {
                "id": f"OUT-{tenant_id[:3].upper()}-{len(state['outbox']) + 1:04d}",
                "tenant": tenant_id,
                "kind": payload["kind"],
                "approval_id": approval_id,
                "summary": _outbox_summary(payload, approval["agent_id"]),
                "payload": payload,
                "approved_by": actor,
                "published_at": now_iso(),
            }
            state["outbox"].append(outbox_entry)
            if len(state["outbox"]) > MAX_OUTBOX:
                del state["outbox"][:-MAX_OUTBOX]
            for run in state["runs"]:
                if run.get("approval") and run["approval"]["id"] == approval_id:
                    run["published"] = True
                    run["approval"]["status"] = "approved"
                    run["approval"]["decided_by"] = actor
            append_audit(tenant_id, actor, "approval.approved", {
                "approval_id": approval_id, "outbox_id": outbox_entry["id"], "payload_hash": approval["payload_hash"],
            })
            append_audit(tenant_id, actor, "package.published", {
                "outbox_id": outbox_entry["id"], "kind": payload["kind"], "tenant": tenant_id,
            })
        else:
            approval["status"] = "rejected"
            for run in state["runs"]:
                if run.get("approval") and run["approval"]["id"] == approval_id:
                    run["approval"]["status"] = "rejected"
                    run["approval"]["decided_by"] = actor
            append_audit(tenant_id, actor, "approval.rejected", {"approval_id": approval_id})
        return {
            "approval": deepcopy(approval),
            "outbox_entry": deepcopy(outbox_entry),
            "audit_chain": verify_audit(tenant_id),
        }


def _outbox_summary(payload: dict, agent_id: str) -> str:
    if payload["kind"] == "hunt_package":
        return f"Hunt package for {payload['exposure_id']} on {payload['asset']} ({payload['technique']})"
    return f"SOC briefing for top exposure {payload['top_exposure']} ({len(payload['exposure_ids'])} exposures)"


def configure_agent(tenant_id: str, config: dict, role: str, actor: str) -> dict:
    with LOCK:
        state = _tenant_state(tenant_id)
        if not permissions.allowed(role, "configure_agent"):
            append_audit(tenant_id, actor, "agent.configure_denied", {"role": role})
            raise ApiError(403, f"role {role} cannot configure agents; tenant-admin role required")
        errors = validate_config(config, role)
        if errors:
            return {"ok": False, "errors": errors, "config": None}
        clean = sanitized_config(config)
        state["configs"][clean["id"]] = clean
        append_audit(tenant_id, actor, "agent.configured", {
            "agent_id": clean["id"], "modules": clean["modules"], "tools": clean["tools"],
            "require_approval": clean["require_approval"],
        })
        return {"ok": True, "errors": [], "config": deepcopy(clean)}


def probe_access(caller_tenant: str, target_tenant: str, action: str, role: str, actor: str) -> dict:
    with LOCK:
        _tenant_state(caller_tenant)
        if target_tenant not in STORE:
            append_audit(caller_tenant, actor, "tenant.access_denied", {"target_tenant": target_tenant, "action": action})
            return {"allowed": False, "caller_tenant": caller_tenant, "target_tenant": target_tenant, "action": action,
                    "role": role, "reason": f"tenant {target_tenant} does not exist; nothing was returned"}
        if not permissions.tenant_allowed(caller_tenant, target_tenant):
            append_audit(caller_tenant, actor, "tenant.access_denied", {"target_tenant": target_tenant, "action": action})
            return {"allowed": False, "caller_tenant": caller_tenant, "target_tenant": target_tenant, "action": action,
                    "role": role, "reason": f"request guard rejected cross-tenant scope: {caller_tenant} cannot read {target_tenant}",
                    "audited": True}
        if not permissions.allowed(role, action):
            append_audit(caller_tenant, actor, "permission.denied", {"action": action, "role": role})
            return {"allowed": False, "caller_tenant": caller_tenant, "target_tenant": target_tenant, "action": action,
                    "role": role, "reason": f"role {role} lacks permission for {action}", "audited": True}
        return {"allowed": True, "caller_tenant": caller_tenant, "target_tenant": target_tenant, "action": action,
                "role": role, "reason": f"same tenant and role {role} permits {action}", "audited": False}


def state_view(tenant_id: str, role: str) -> dict:
    with LOCK:
        state = _tenant_state(tenant_id)
        tenant = _tenant_def(tenant_id)
        feed_examined, _events = guardrails.scan_feed(domain.feed_items_for(tenant_id))
        feed_public = []
        for item in feed_examined:
            feed_public.append({
                "id": item["id"],
                "name": item["name"],
                "pattern": item["pattern"],
                "source": item["source"],
                "confidence": item["confidence"],
                "quarantined": item["quarantined"],
                "quarantine_reasons": item["quarantine_reasons"],
                "description": item["safe_text"],
            })
        chain = verify_audit(tenant_id)
        can_audit = permissions.allowed(role, "view_audit")
        return {
            "tenant": tenant,
            "role": role,
            "exposures": domain.ranked_exposures(tenant_id),
            "feed_items": feed_public,
            "agents": [deepcopy(c) for c in state["configs"].values()],
            "runs": [
                {
                    "id": r["id"], "agent_id": r["agent_id"], "agent_name": r["agent_name"],
                    "actor": r["actor"], "role": r["role"], "created_at": r["created_at"],
                    "approval_status": (r.get("approval") or {}).get("status"),
                    "published": r.get("published", False),
                }
                for r in state["runs"][-12:]
            ],
            "approvals": deepcopy(state["approvals"]),
            "outbox": deepcopy(state["outbox"]),
            "audit": deepcopy(state["audit"]) if can_audit else [],
            "audit_visible": can_audit,
            "audit_chain": chain,
            "audit_chain_ok": chain["ok"],
            "permissions": permissions.matrix(),
            "roles": permissions.ROLES,
            "modules": config_module_catalog(),
            "tools": config_tool_catalog(),
            "tenants": domain.tenants(),
        }


def config_module_catalog() -> list[dict]:
    from .config import module_catalog

    return module_catalog()


def config_tool_catalog() -> list[dict]:
    from .config import tool_catalog

    return tool_catalog()
