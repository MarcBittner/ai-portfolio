"""Deterministic model of the landing zone: accounts, state layout, guardrails, findings and fixes."""

from __future__ import annotations

from typing import Any

from . import data

Cfg = dict[str, Any]


def _n(v: int) -> str:
    return f"{v:,}"


def services(cfg: Cfg) -> list[str]:
    return [cfg["service"], *(f"{cfg['service']}-{i}" for i in range(2, cfg["extra_services"] + 2))]


def accounts(cfg: Cfg) -> list[dict[str, str]]:
    out = [
        {"name": name, "ou": ou, "role": role, "kind": "core"}
        for name, ou, role in data.CORE_ACCOUNTS
    ]
    if cfg["account_model"] == "per-env-accounts":
        for svc in services(cfg):
            for env in cfg["environments"]:
                ou = data.PROD_OU if env == "prod" else data.NONPROD_OU
                out.append({"name": f"{svc}-{env}", "ou": ou, "role": f"{env} workload", "kind": "workload"})
    else:
        for svc in services(cfg):
            note = "prod runs as a Terraform workspace in this account" if "prod" in cfg["environments"] else "non-prod only"
            out.append({"name": f"{svc}-nonprod", "ou": data.NONPROD_OU, "role": note, "kind": "workload"})
    return out


def workload_accounts(cfg: Cfg) -> list[dict[str, str]]:
    return [a for a in accounts(cfg) if a["kind"] == "workload"]


def prod_account(cfg: Cfg) -> str:
    if cfg["account_model"] == "per-env-accounts":
        return f"{cfg['service']}-prod"
    return f"{cfg['service']}-nonprod"


def org(cfg: Cfg) -> dict[str, Any]:
    scps = list(data.BASELINE_SCPS)
    if cfg["region_scp"]:
        scps.append(data.REGION_SCP)
    root_scps = ["DenyLeaveOrganization", "DenyBillingChanges"]
    accts = accounts(cfg)
    by_ou: dict[str, list[dict[str, str]]] = {}
    for a in accts:
        by_ou.setdefault(a["ou"], []).append({"name": a["name"], "role": a["role"]})
    ous = []
    for path in ("Security", "Infrastructure", data.PROD_OU, data.NONPROD_OU):
        inherited = root_scps + [s for s in scps if s not in root_scps]
        ous.append({"path": path, "accounts": by_ou.get(path, []), "scps": inherited})
    return {"management_account": "management", "root_scps": root_scps, "ous": ous,
            "account_factory": "aws_organizations_account under the target OU; guardrails are inherited from the OU"}


def state(cfg: Cfg) -> dict[str, Any]:
    acct = prod_account(cfg)
    per_env = cfg["account_model"] == "per-env-accounts"
    bucket = f"tfstate-{acct}" if cfg["state_location"] == "workload-accounts" else "tfstate-management"
    key = (f"accounts/{acct}/prod/service.tfstate" if per_env
           else "workspaces/prod/service.tfstate")
    lock = cfg["state_lock"]
    return {
        "bucket": bucket,
        "key": key,
        "region": cfg["region"],
        "encryption": "aws:kms (customer-managed key alias/terraform-state)" if cfg["state_encryption"] == "aws:kms" else "AES256 (AWS-managed)",
        "kms_key_id": "alias/terraform-state" if cfg["state_encryption"] == "aws:kms" else "",
        "lock": {"none": "none", "s3-native": "S3 lock file (use_lockfile = true)",
                 "dynamodb": "DynamoDB table tfstate-lock"}[lock],
        "use_lockfile": lock == "s3-native",
        "dynamodb_table": "tfstate-lock" if lock == "dynamodb" else "",
        "hardened": cfg["state_bucket_hardened"],
        "workspaces": ("one state key per workload account and component; workspaces are not used for environment "
                       "isolation (only short-lived parallel previews of one account)"
                       if per_env else
                       "prod is selected with terraform workspace select prod inside one account; a workspace is a "
                       "key in one bucket, not an isolation boundary"),
        "version_pin": data.TERRAFORM_VERSION,
    }


def guardrails(cfg: Cfg) -> list[dict[str, Any]]:
    prod_sep = cfg["account_model"] == "per-env-accounts" or "prod" not in cfg["environments"]
    return [
        {"id": "prod-account", "name": "Prod in its own workload account", "ok": prod_sep,
         "detail": f"prod account: {prod_account(cfg)}" if prod_sep else f"prod shares {prod_account(cfg)} via workspaces"},
        {"id": "state-location", "name": "State bucket in the owning workload account", "ok": cfg["state_location"] == "workload-accounts",
         "detail": "one state bucket per workload account" if cfg["state_location"] == "workload-accounts" else "state bucket in the management account"},
        {"id": "state-cmk", "name": "State encrypted with a customer-managed KMS key", "ok": cfg["state_encryption"] == "aws:kms",
         "detail": "key policy names only the state roles" if cfg["state_encryption"] == "aws:kms" else "AWS-managed AES256 key"},
        {"id": "state-lock", "name": "State locking on", "ok": cfg["state_lock"] != "none",
         "detail": "S3 lock file" if cfg["state_lock"] == "s3-native" else ("DynamoDB table" if cfg["state_lock"] == "dynamodb" else "no lock")},
        {"id": "bucket-hardening", "name": "State bucket Block Public Access and versioning", "ok": bool(cfg["state_bucket_hardened"]),
         "detail": "four public access block flags plus versioning" if cfg["state_bucket_hardened"] else "block public access and versioning not set"},
        {"id": "org-cloudtrail", "name": "Organization CloudTrail to the log archive", "ok": bool(cfg["org_cloudtrail"]),
         "detail": "log-archive account with object-lock retention" if cfg["org_cloudtrail"] else "no organization trail"},
        {"id": "region-scp", "name": "Region SCP on the Workloads OU", "ok": bool(cfg["region_scp"]),
         "detail": data.REGION_SCP if cfg["region_scp"] else "no region restriction"},
        {"id": "iam-least-privilege", "name": "Baseline role scoped to its bucket", "ok": not cfg["iam_wildcard"],
         "detail": "bucket ARN and listed actions" if not cfg["iam_wildcard"] else "wildcard S3 actions on all resources"},
    ]


def state_usd(cfg: Cfg) -> float:
    base = 0.10 * len(workload_accounts(cfg))
    base += 1.0 if cfg["state_encryption"] == "aws:kms" else 0.0
    base += 1.0 if cfg["state_lock"] == "dynamodb" else 0.0
    return round(base, 2)


def metrics(cfg: Cfg) -> dict[str, Any]:
    g = guardrails(cfg)
    return {
        "accounts": len(accounts(cfg)),
        "workload_accounts": len(workload_accounts(cfg)),
        "ous": len(org(cfg)["ous"]),
        "guardrails_ok": sum(1 for x in g if x["ok"]),
        "guardrails_total": len(g),
        "findings": len(findings(cfg)),
        "state_usd": state_usd(cfg),
    }


def _diff(cfg: Cfg, change: str) -> list[str]:
    out = {
        "account:move-prod-now": [
            "- prod runs as a workspace in one workload account",
            "+ prod account created and the 42 live resources moved in the same change",
        ],
        "account:stand-up-prod": [
            "- prod runs as a workspace in the non-prod account",
            "+ <service>-prod account under Workloads/Prod with its own state key and roles",
            "+ old workspace stays read-only; 42 resources migrate in a scheduled window",
        ],
        "state:per-account-bucket": [
            "- backend bucket: tfstate-management (management account)",
            "+ backend bucket: tfstate-<account> in each workload account",
            "+ bucket policy limited to that account's roles",
        ],
        "state:cmk": [
            '- encryption = "AES256"',
            '+ kms_key_id = "alias/terraform-state" (customer-managed)',
        ],
        "state:lockfile": [
            "+ use_lockfile = true (Terraform 1.10+ S3 lock file)",
        ],
        "state:lockfile-dynamodb": [
            "+ dynamodb_table = \"tfstate-lock\" (on-demand, hash key LockID)",
        ],
        "state:harden-bucket": [
            "+ aws_s3_bucket_public_access_block: all four flags true",
            "+ aws_s3_bucket_versioning: Enabled",
        ],
        "org:cloudtrail": [
            "+ organization CloudTrail owned by the management account",
            "+ delivery to log-archive with object-lock retention",
        ],
        "org:region-scp": [
            f"+ attach {data.REGION_SCP} at Workloads/Prod and Workloads/NonProd",
            "+ allowed regions: " + ", ".join(data.US_REGIONS),
        ],
        "iam:narrow-role": [
            '- Action: "s3:*" on Resource: "*"',
            "+ bucket ARN and the listed actions the workload calls",
        ],
    }.get(change, [])
    return out


def _check(rule: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"rule": rule, "ok": ok, "detail": detail}


def blast(cfg: Cfg, change: str) -> dict[str, Any]:
    if change not in data.CHANGES:
        raise KeyError(change)
    after = data.apply(cfg, change)
    before_ok = sum(1 for g in guardrails(cfg) if g["ok"])
    after_ok = sum(1 for g in guardrails(after) if g["ok"])
    checks: list[dict[str, Any]] = []
    checks.append(_check("guardrails", after_ok >= before_ok,
                         f"safeguards {before_ok} to {after_ok} of {len(guardrails(cfg))}; none removed"))
    if change == "account:move-prod-now":
        checks.append(_check("live_state_move", False,
                             "1 live prod workspace with 42 resources would move to a new account without a backup or a rehearsal window"))
    elif change == "account:stand-up-prod":
        checks.append(_check("live_state_move", True,
                             "0 existing resources moved; new prod state starts in the new account and the old workspace stays read-only until the scheduled move of 42 resources"))
    elif change == "state:per-account-bucket":
        checks.append(_check("live_state_move", True,
                             "terraform init -migrate-state after a state backup copies state; 0 resources replaced"))
    else:
        checks.append(_check("live_state_move", True, "backend key unchanged; 0 resources moved or replaced"))
    if change.startswith("account:"):
        detail = "2 accounts touched (new prod account and the old non-prod account)"
    elif change == "state:per-account-bucket":
        detail = f"{len(workload_accounts(cfg))} workload accounts touched"
    else:
        detail = f"1 account touched ({prod_account(cfg)})"
    checks.append(_check("accounts_touched", True, detail))
    region = cfg["region"]
    checks.append(_check("region", True,
                         f"resources stay in {region}; the approved region list is governed by {data.REGION_SCP}"))
    delta = round(state_usd(after) - state_usd(cfg), 2)
    checks.append(_check("cost", delta <= 25.0,
                         f"state cost changes by {'+' if delta >= 0 else '-'}${abs(delta):.2f} a month to ${state_usd(after):.2f}"))
    return {"blocked": any(not c["ok"] for c in checks), "checks": checks}


def findings(cfg: Cfg) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if cfg["account_model"] == "shared-account" and "prod" in cfg["environments"]:
        ch = "account:move-prod-now"
        acct = prod_account(cfg)
        alt = "account:stand-up-prod"
        out.append({
            "id": ch, "kind": "account_isolation",
            "title": "Prod shares a workload account with non-prod",
            "rationale": (f"Prod runs as a Terraform workspace in {acct} beside dev and staging. A workspace is a key in "
                          "one state bucket, not an isolation boundary: the same IAM roles, quotas and keypress surface "
                          f"reach production. Prod belongs in its own account under {data.PROD_OU}."),
            "option": "account_model", "current": cfg["account_model"],
            "change": ch, "blast": blast(cfg, ch), "diff": _diff(cfg, ch),
            "alternative": {
                "id": alt, "label": "Stand up the prod account first (staged)",
                "rationale": ("Create the prod account through the account factory, apply the baseline modules there "
                              "with a fresh state key and point new prod applies at it. Keep the old workspace read-only "
                              "and migrate its 42 resources in a scheduled window with terraform state mv."),
                "blast": blast(cfg, alt), "diff": _diff(cfg, alt),
            },
        })
    if cfg["state_location"] == "management":
        ch = "state:per-account-bucket"
        out.append({
            "id": ch, "kind": "state_location",
            "title": "Workload state lives in the management account",
            "rationale": ("Every workload role that can write state reaches a shared bucket in the management account, "
                          "so one mistake reaches the whole organization. Keep state in the workload account that owns "
                          "the resources, with a bucket policy that lists only that account's roles."),
            "option": "state_location", "current": cfg["state_location"],
            "change": ch, "blast": blast(cfg, ch), "diff": _diff(cfg, ch),
        })
    if cfg["state_encryption"] != "aws:kms":
        ch = "state:cmk"
        out.append({
            "id": ch, "kind": "state_encryption",
            "title": "Terraform state uses an AWS-managed key",
            "rationale": ("State holds resource attributes and generated credentials such as database endpoints and "
                          "secret names. Regulated workloads need a customer-managed KMS key with a narrow key policy "
                          "so access can be revoked and audited."),
            "option": "state_encryption", "current": cfg["state_encryption"],
            "change": ch, "blast": blast(cfg, ch), "diff": _diff(cfg, ch),
        })
    if cfg["state_lock"] == "none":
        ch = "state:lockfile"
        alt = "state:lockfile-dynamodb"
        out.append({
            "id": ch, "kind": "state_lock",
            "title": "Remote state has no lock",
            "rationale": ("Two applies at once can overwrite each other's state. Terraform 1.10 and later write an S3 "
                          "lock file with use_lockfile = true; older versions need a DynamoDB table."),
            "option": "state_lock", "current": cfg["state_lock"],
            "change": ch, "blast": blast(cfg, ch), "diff": _diff(cfg, ch),
            "alternative": {
                "id": alt, "label": "Use a DynamoDB lock table instead (Terraform before 1.10)",
                "rationale": ("Create one on-demand table with hash key LockID in the state account and set "
                              "dynamodb_table, for teams not yet on Terraform 1.10."),
                "blast": blast(cfg, alt), "diff": _diff(cfg, alt),
            },
        })
    if not cfg["state_bucket_hardened"]:
        ch = "state:harden-bucket"
        out.append({
            "id": ch, "kind": "state_bucket",
            "title": "State bucket lacks Block Public Access and versioning",
            "rationale": ("Without the four public access block flags and versioning, an ACL mistake can expose state "
                          "and an overwritten or deleted state cannot be rolled back. Turn both on in the state-backend "
                          "module."),
            "option": "state_bucket_hardened", "current": cfg["state_bucket_hardened"],
            "change": ch, "blast": blast(cfg, ch), "diff": _diff(cfg, ch),
        })
    if not cfg["org_cloudtrail"]:
        ch = "org:cloudtrail"
        out.append({
            "id": ch, "kind": "audit_trail",
            "title": "New accounts are not on an organization CloudTrail",
            "rationale": ("Audit evidence for every account needs management events delivered to the log-archive account "
                          "with object-lock retention. An organization trail applies to accounts created later by the "
                          "factory, not only to the ones that exist today."),
            "option": "org_cloudtrail", "current": cfg["org_cloudtrail"],
            "change": ch, "blast": blast(cfg, ch), "diff": _diff(cfg, ch),
        })
    if not cfg["region_scp"]:
        ch = "org:region-scp"
        out.append({
            "id": ch, "kind": "region_guardrail",
            "title": "No SCP limits resource regions",
            "rationale": (f"Without an SCP on the Workloads OU a new account can create resources in any region, outside "
                          f"the {len(data.US_REGIONS)}-region US set and the residency boundary. Attach {data.REGION_SCP} "
                          "once at the OU so every account created later inherits it."),
            "option": "region_scp", "current": cfg["region_scp"],
            "change": ch, "blast": blast(cfg, ch), "diff": _diff(cfg, ch),
        })
    if cfg["iam_wildcard"]:
        ch = "iam:narrow-role"
        out.append({
            "id": ch, "kind": "iam_least_privilege",
            "title": "Baseline service role grants wildcard S3 actions",
            "rationale": ("The baseline role grants s3 on every resource without a condition. Scope it to the service "
                          "bucket ARN and the actions the workload calls, so a compromised task cannot read the state "
                          "bucket or the log archive."),
            "option": "iam_wildcard", "current": cfg["iam_wildcard"],
            "change": ch, "blast": blast(cfg, ch), "diff": _diff(cfg, ch),
        })
    return out


def find(cfg: Cfg, change: str) -> dict[str, Any]:
    for f in findings(cfg):
        if f["id"] == change or f.get("change") == change:
            return f
        al = f.get("alternative")
        if al and al["id"] == change:
            return {**f, "id": change, "title": al["label"],
                    "rationale": f["rationale"] + " " + al["rationale"],
                    "blast": al["blast"], "diff": al["diff"], "change": change}
    raise KeyError(change)


def convergence(cfg: Cfg) -> Cfg:
    out = data.clone(cfg)
    for f in findings(out):
        change = f["id"]
        if f["blast"]["blocked"] and f.get("alternative"):
            change = f["alternative"]["id"]
        out = data.apply(out, change)
    return out


def evidence(cfg: Cfg) -> list[dict[str, Any]]:
    rows = [
        ("AC-2", "Least privilege and account isolation",
         (not cfg["iam_wildcard"]) and (cfg["account_model"] == "per-env-accounts" or "prod" not in cfg["environments"]),
         "prod in its own account and the baseline role scoped to its bucket"
         if (not cfg["iam_wildcard"]) and (cfg["account_model"] == "per-env-accounts" or "prod" not in cfg["environments"])
         else "prod shares an account or the baseline role uses wildcard actions"),
        ("AU-2", "Audit logging to the log archive", bool(cfg["org_cloudtrail"]),
         "organization CloudTrail delivers to log-archive with object-lock retention"
         if cfg["org_cloudtrail"] else "no organization trail covers new accounts"),
        ("SC-13", "Encryption at rest with a customer-managed key", cfg["state_encryption"] == "aws:kms",
         "state encrypted with the customer-managed key alias/terraform-state"
         if cfg["state_encryption"] == "aws:kms" else "state encrypted with the AWS-managed key"),
        ("CM-6", "Configuration guardrails",
         bool(cfg["region_scp"]) and bool(cfg["state_bucket_hardened"]) and cfg["state_lock"] != "none",
         "region SCP, bucket hardening and state locking all on"
         if bool(cfg["region_scp"]) and bool(cfg["state_bucket_hardened"]) and cfg["state_lock"] != "none"
         else "a region SCP, bucket hardening or a state lock is missing"),
    ]
    return [{"control": c, "title": t, "status": "pass" if ok else "fail", "detail": d} for c, t, ok, d in rows]


def scale(cfg: Cfg) -> list[dict[str, Any]]:
    """What the organization looks like as services onboard: the account factory adds accounts under the right OU."""
    rows = []
    for extra in (0, 1, 3):
        c = {**cfg, "extra_services": extra}
        accts = accounts(c)
        rows.append({
            "services": len(services(c)),
            "accounts": len(accts),
            "workload_accounts": len(workload_accounts(c)),
            "prod_guarded": sum(1 for g in guardrails(c) if g["ok"]),
            "scps_inherited": len(org(c)["ous"][-1]["scps"]),
            "added_via": "account factory under the target OU, guardrails inherited" if extra else "current",
        })
    return rows


def summary(cfg: Cfg) -> dict[str, Any]:
    return {"metrics": metrics(cfg), "guardrails": guardrails(cfg)}
