"""The synthetic platform. All names, counts and prices are fictional."""

from __future__ import annotations

import copy
from typing import Any

POLICY = {
    "max_rebuild": 12,
    "max_active": 5,
    "min_autostop_h": 2,
    "rec_autostop_h": 4,
    "max_key_age_days": 90,
    "max_group_pct": 75,
    "mirror_budget_usd": 100,
}

REQUIRES = {
    "1.30": {"vpc-cni": "1.18.0", "coredns": "1.11.1", "cluster-autoscaler": "1.30.0"},
    "1.31": {"vpc-cni": "1.18.3", "coredns": "1.11.3", "cluster-autoscaler": "1.31.0"},
}
SUPPORT_DAYS = {"1.29": 38, "1.30": 390, "1.31": 700}
EXT_SUPPORT_USD_MONTH = 365.0
MIRROR_USD_MONTH = 40.0


def _tpl(id_: str, ver: str, autostop: int | None, attempts: int, causes: dict[str, int]) -> dict[str, Any]:
    return {"id": id_, "git_version": ver, "autostop_h": autostop, "attempts": attempts,
            "failures": causes}


def _ws(prefix: str, n: int, tpl: str, ver: str, idle: float, usd_hour: float, active_mod: int,
        stale: int = 0, stale_ver: str = "") -> list[dict[str, Any]]:
    return [{"id": f"{prefix}-{i:02d}", "template": tpl, "version": stale_ver if i < stale else ver,
             "idle_h_day": idle, "usd_hour": usd_hour, "active": i % active_mod == 0}
            for i in range(n)]


def seed_env() -> dict[str, Any]:
    return {
        "name": "Platform ORD (synthetic)",
        "policy": dict(POLICY),
        "cluster": {
            "version": "1.29", "support_days": SUPPORT_DAYS["1.29"],
            "nodegroups": [{"id": "ng-workspaces", "nodes": 18}, {"id": "ng-system", "nodes": 4},
                           {"id": "ng-agents", "nodes": 3}],
            "addons": {"vpc-cni": "1.15.0", "coredns": "1.11.1", "cluster-autoscaler": "1.29.2"},
        },
        "templates": [
            _tpl("go-backend", "v14", 8, 310, {"user_quota": 4, "tf_timeout": 3}),
            _tpl("data-science", "v7", None, 140, {"image_pull_rate_limit": 38, "user_quota": 6}),
            _tpl("web-frontend", "v22", 8, 260, {"tf_timeout": 5}),
            _tpl("agent-sandbox", "v3", None, 60, {"user_quota": 2}),
        ],
        "workspaces": [
            *_ws("go", 22, "go-backend", "v14", 3.0, 0.19, 5, stale=18, stale_ver="v12"),
            *_ws("ds", 8, "data-science", "v7", 14.0, 0.90, 3),
            *_ws("web", 10, "web-frontend", "v22", 2.5, 0.11, 4),
            *_ws("agt", 4, "agent-sandbox", "v3", 6.0, 0.12, 2),
        ],
        "release": {"workflow": "release.yml", "targets": ["container registry", "download bucket", "package tap"],
                    "static_keys": [{"name": "PUBLISH_KEY_ID", "age_days": 412},
                                    {"name": "BUCKET_KEY_ID", "age_days": 275}],
                    "artifacts_30d": 14, "signed_30d": 0, "in_flight": False, "dry_run_ok": True},
        "broken": [],
    }


def clone(env: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(env)
