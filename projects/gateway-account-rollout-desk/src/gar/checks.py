"""Rollout checks over a LiteLLM-style proxy config plus a team/account snapshot.

`teams` and `account` are an export block this demo defines; they are not LiteLLM config keys.
"""

from __future__ import annotations

import yaml

ENV = "os.environ/"


def _env(v) -> bool:
    return isinstance(v, str) and v.startswith(ENV)


def _models(cfg: dict) -> list[dict]:
    return [m for m in cfg.get("model_list") or [] if isinstance(m, dict)]


def _fallback_groups(cfg: dict) -> set[str]:
    out: set[str] = set()
    for f in (cfg.get("router_settings") or {}).get("fallbacks") or []:
        if isinstance(f, dict):
            out.update(f)
    return out


def _finding(fid: str, title: str, severity: str, ok: bool, evidence: str, fix: str) -> dict:
    return {"id": fid, "title": title, "severity": severity, "ok": ok, "evidence": evidence, "fix": "" if ok else fix}


def check_config(text: str) -> dict:
    try:
        cfg = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return {"error": f"config is not valid YAML: {str(exc).splitlines()[0]}", "findings": [], "cfg": {}}
    if not isinstance(cfg, dict):
        return {"error": "config must be a YAML mapping", "findings": [], "cfg": {}}
    gs = cfg.get("general_settings") or {}
    rs = cfg.get("router_settings") or {}
    ls = cfg.get("litellm_settings") or {}
    teams = [t for t in cfg.get("teams") or [] if isinstance(t, dict)]
    models = _models(cfg)
    replicas = int((cfg.get("account") or {}).get("replicas", 1) or 1)
    f: list[dict] = []

    mk = gs.get("master_key")
    f.append(_finding("master_key_env", "Master key comes from the environment", "blocker", _env(mk),
                      "master_key is read from the environment" if _env(mk) else ("master_key is a literal in the file" if mk else "no master_key set"),
                      "general_settings:\n  master_key: os.environ/LITELLM_MASTER_KEY"))
    db = gs.get("database_url")
    f.append(_finding("database", "Database configured for virtual keys, teams and spend", "blocker", bool(db),
                      "database_url set" if db else "no database_url: no virtual keys, team budgets or spend tracking",
                      "general_settings:\n  database_url: os.environ/DATABASE_URL"))
    literal = [m.get("model_name", "?") for m in models if (m.get("litellm_params") or {}).get("api_key") and not _env(m["litellm_params"]["api_key"])]
    f.append(_finding("provider_keys_env", "Provider keys are not in the file", "blocker", not literal,
                      "every provider key is an environment reference" if not literal else f"literal provider key in: {', '.join(literal)}",
                      "litellm_params:\n  api_key: os.environ/PROVIDER_API_KEY   # rotate the key that was in the file"))
    nb = [t.get("name", "?") for t in teams if not (t.get("max_budget") and t.get("budget_duration"))]
    f.append(_finding("team_budgets", "Every team has a budget and a reset period", "warn", not nb,
                      f"{len(teams)} teams, all budgeted" if not nb else f"no budget on: {', '.join(nb)}",
                      "POST /team/new  {\"team_alias\": \"<team>\", \"max_budget\": 500, \"budget_duration\": \"30d\"}"))
    nl = [t.get("name", "?") for t in teams if not (t.get("rpm_limit") or t.get("tpm_limit"))]
    f.append(_finding("team_limits", "Every team has a request or token limit", "warn", not nl,
                      "all teams limited" if not nl else f"no rpm/tpm limit on: {', '.join(nl)}",
                      "POST /team/update  {\"team_id\": \"<id>\", \"rpm_limit\": 300, \"tpm_limit\": 200000}"))
    fb = _fallback_groups(cfg)
    names = [m.get("model_name") for m in models]
    bare = sorted({n for n in names if n and names.count(n) < 2 and n not in fb})
    f.append(_finding("fallbacks", "Each model group has a second deployment or a fallback", "warn", not bare,
                      "every group has a fallback or two deployments" if not bare else f"single deployment, no fallback: {', '.join(bare)}",
                      "router_settings:\n  fallbacks: [{\"%s\": [\"<second-group>\"]}]" % (bare[0] if bare else "model-group")))
    retries, timeout = rs.get("num_retries"), rs.get("timeout")
    f.append(_finding("retries_timeout", "Retries and a request timeout are set", "warn", bool(retries) and bool(timeout),
                      f"num_retries {retries}, timeout {timeout}s" if retries and timeout else f"num_retries {retries}, timeout {timeout}",
                      "router_settings:\n  num_retries: 2\n  timeout: 30"))
    redis = bool(rs.get("redis_host") or rs.get("redis_url"))
    f.append(_finding("shared_limits", "Rate limits are shared across proxy replicas", "warn", replicas < 2 or redis,
                      f"{replicas} replica(s), redis {'set' if redis else 'not set'}" + ("" if replicas < 2 or redis else ": each replica counts limits on its own"),
                      "router_settings:\n  redis_host: os.environ/REDIS_HOST\n  redis_port: 6379"))
    gr = [g for g in ls.get("guardrails") or [] if isinstance(g, dict)]
    f.append(_finding("guardrails", "At least one guardrail runs before the model call", "warn", bool(gr),
                      f"{len(gr)} guardrail(s): {', '.join(str(g.get('guardrail_name')) for g in gr)}" if gr else "no guardrails configured",
                      "litellm_settings:\n  guardrails:\n    - guardrail_name: pii-mask\n      litellm_params: {guardrail: presidio, mode: pre_call}"))
    cb = ls.get("success_callback") or []
    f.append(_finding("spend_logging", "Requests are logged to an observability sink", "warn", bool(cb),
                      f"success_callback: {', '.join(map(str, cb))}" if cb else "no success_callback: the customer cannot see per-request cost",
                      "litellm_settings:\n  success_callback: [langfuse]"))
    return {"error": "", "findings": f, "cfg": cfg}


def verdict(findings: list[dict]) -> dict:
    blockers = [x["id"] for x in findings if not x["ok"] and x["severity"] == "blocker"]
    warns = [x["id"] for x in findings if not x["ok"] and x["severity"] == "warn"]
    v = "fix_first" if blockers else ("polish" if warns else "ready")
    return {"verdict": v, "blockers": blockers, "warnings": warns, "passed": sum(x["ok"] for x in findings), "total": len(findings)}
