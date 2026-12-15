"""Per-target compliance checklist computed from the real .tfvars variant files."""
from __future__ import annotations

import os
from pathlib import Path

DEPLOY_DIR = Path(os.environ.get("REDBIRD_DEPLOY_DIR", Path(__file__).resolve().parents[2] / "deploy"))
VARIANTS = ["cloud", "private-vpc", "on-prem"]
LABELS = {"cloud": "Vendor-hosted cloud", "private-vpc": "Customer private VPC", "on-prem": "On-prem cluster"}


def parse_tfvars(text: str) -> dict:
    out: dict = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" not in line:
            continue
        k, v = (x.strip() for x in line.split("=", 1))
        if v.startswith("["):
            out[k] = [x.strip().strip('"') for x in v.strip("[]").split(",") if x.strip()]
        elif v in ("true", "false"):
            out[k] = v == "true"
        elif v.lstrip("-").isdigit():
            out[k] = int(v)
        else:
            out[k] = v.strip('"')
    return out


def load(variant: str) -> dict:
    return parse_tfvars((DEPLOY_DIR / "terraform" / "variants" / f"{variant}.tfvars").read_text())


def checks(cfg: dict) -> list[dict]:
    enc = bool(cfg.get("storage_encrypted")) and bool(cfg.get("encryption_key"))
    roles = cfg.get("rbac_roles") or []
    rbac = bool(roles) and "*" not in roles
    backup = cfg.get("backup_retention_days", 0) >= 7
    owner = bool(cfg.get("owner"))
    alerts = bool(cfg.get("alarm_target"))
    return [
        {"id": "encryption", "label": "Encryption at rest", "pass": enc, "detail": f"storage_encrypted={cfg.get('storage_encrypted')}, key={cfg.get('encryption_key') or 'none'}"},
        {"id": "rbac", "label": "Role-based access", "pass": rbac, "detail": "roles: " + (", ".join(roles) or "none") + ("; wildcard role present" if "*" in roles else "")},
        {"id": "backups", "label": "Backups (7 days or more)", "pass": backup, "detail": f"backup_retention_days={cfg.get('backup_retention_days', 0)}"},
        {"id": "owner", "label": "Named owner", "pass": owner, "detail": f"owner={cfg.get('owner') or 'unset'}"},
        {"id": "alerts", "label": "Alerts wired", "pass": alerts, "detail": f"alarm_target={cfg.get('alarm_target') or 'unset'}"},
    ]


def report(variant: str) -> dict:
    cfg = load(variant)
    cs = checks(cfg)
    return {"variant": variant, "label": LABELS[variant], "target": cfg.get("target"), "checks": cs,
            "passed": sum(c["pass"] for c in cs), "total": len(cs), "all_pass": all(c["pass"] for c in cs), "config": cfg}
