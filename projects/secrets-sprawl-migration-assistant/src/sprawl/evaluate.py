"""Offline eval: labelled lines, risk cases, logs, friction sentences and mutated artefacts that must stay blocked.

The cases were written next to the rules: a regression guard, not a benchmark. Known misses are kept in the corpus and listed.
"""
from __future__ import annotations

import copy
import json
from typing import Any

from .classify import build_groups
from .data import CUSTOMERS, PGS, RDS, v
from .diagnose import diagnose
from .feedback import extract_rules
from .plan import build_plan
from .scan import scan_customer, scan_text
from .validate import order_problems, validate

AWS = v("AKIA", "9TLQ2WXM4NVB7ZRC")
AWS_SEC = v("kT3Zr8LwQ", "x1vN7yTb", "C5mHd2JfA9sGe4Uo6Xk0RiVl")
GH = v("gh", "p_", "Wq7Zx2KwN9vTb4MpR5cYdH1JfA8sGe3Uo6Xk")
STRIPE = v("sk_", "live_", "51Qw8ZrLkV7xTn5MpB2cYd")
SLACK = v("xox", "b-", "2468013579-Qw8Zr3LkV7xTn5Mp")
PW = v("Hq7", "Lm2ZxV9nKr4")

LINES: list[tuple[str, list[tuple[str, str]]]] = [
    (f"AWS_ACCESS_KEY_ID={AWS}", [("AWS_ACCESS_KEY_ID", "aws_access_key")]),
    (f"  AWS_SECRET_ACCESS_KEY: {AWS_SEC}", [("AWS_SECRET_ACCESS_KEY", "aws_secret_key")]),
    (f"export GITHUB_TOKEN={GH}", [("GITHUB_TOKEN", "github_token")]),
    (f"STRIPE_API_KEY={STRIPE}", [("STRIPE_API_KEY", "stripe_live")]),
    (f"slack_token = '{SLACK}'", [("SLACK_TOKEN", "slack_token")]),
    (f"DATABASE_URL={PGS}app:{PW}@db.internal:5432/app", [("DATABASE_URL", "db_url")]),
    (f"REDIS_URL: {RDS}cache:{PW}@redis:6379/0", [("REDIS_URL", "db_url")]),
    (f'password = "{PW}"', [("PASSWORD", "password")]),
    (f"JWT_SECRET={PW}", [("JWT_SECRET", "signing_secret")]),
    (f"curl -H 'Authorization: Bearer {GH}' https://api.example/x", [("GITHUB_TOKEN", "github_token")]),
    ("DATABASE_URL={PGS}user:pass@localhost:5432/app", []),
    ("STRIPE_API_KEY=sk_test_changeme", []),
    ("JWT_SECRET=<generate-me>", []),
    ("API_TOKEN=${API_TOKEN}", []),
    ("REGISTRY_TOKEN: ${{ secrets.REGISTRY_TOKEN }}", []),
    ("SLACK_BOT_TOKEN = os.environ['SLACK_BOT_TOKEN']", []),
    ("image: ghcr.io/org/app@sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08", []),
    ("commit 7d6c5b4e9f2a1b3c8d0e4f5a6b7c8d9e0f1a2b3c", []),
    ("request_id: 3f2b8c1e-9a4d-4e7b-8c2d-1a5f6e7d8c9b", []),
    ("PASSWORD_RESET_URL=https://app.example/reset", []),
    ("TOKEN_TTL_SECONDS=86400", []),
    ("# set API_KEY in your environment before running", []),
    (v("-----BEGIN ", "RSA PRIVATE KEY-----"), [("SSH_PRIVATE_KEY", "private_key")]),
]
KNOWN_MISSES: list[tuple[str, list[tuple[str, str]]]] = [
    (f'conn = "{PW}{PW}"', [("CONN", "password")]),
    ('password_policy: "Min8CharsMixedCase!"', []),
]

RISK_CASES = [
    ("prod cloud key committed to the tree", {"files": {".env.production": f"AWS_ACCESS_KEY_ID={AWS}\n"}, "tracked": [".env.production"]},
     "critical", "required"),
    ("staging test key in an untracked file", {"files": {".env.staging": f"STRIPE_API_KEY={v('sk_', 'test_', '51Qw8ZrLkV7xTn5MpB2cYd')}\n"},
                                               "tracked": []}, "low", "none"),
    ("prod password only in the runtime environment", {"files": {}, "tracked": [], "env_dump": {"label": "env:h", "env": "prod",
                                                       "text": f"DB_PASSWORD={PW}\n"}}, "medium", "none"),
    ("same value in staging and prod", {"files": {".env.production": f"JWT_SECRET={PW}\n", ".env.staging": f"JWT_SECRET={PW}\n"},
                                       "tracked": [".env.production", ".env.staging"]}, "critical", "required"),
    ("removed from the tree, still in history", {"files": {}, "tracked": [], "history": [
        {"sha": "abc1234", "date": "2026-01-05", "path": ".env.production", "action": "add", "text": f"GITHUB_TOKEN={GH}\n"}]},
     "high", "required"),
]
LOGS = [
    ("scope_missing", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/ledger 403 forbidden: identity ci has no read permission"),
    ("scope_missing", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/x 403 access denied for this folder"),
    ("ip_blocked", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/x 403 ip address 34.1.2.3 not in the allowlist"),
    ("identity_expired", "2026-11-21T09:00:11Z POST /api/auth/login 401 invalid client secret"),
    ("identity_expired", "2026-11-21T09:00:11Z POST /api/auth/login 401 token expired at 2026-11-20"),
    ("tls_trust", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB 502 x509: certificate signed by unknown authority"),
    ("env_slug", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=production&path=/a 404 environment 'production' not found"),
    ("path_missing", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/a 404 secret not found at path"),
    ("rate_limited", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/a 429 too many requests"),
    ("upstream", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/a 503 service unavailable"),
    ("healthy", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/a 200 ok 41ms"),
    ("inconclusive", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/a 418 teapot"),
    ("identity_expired", "2026-11-21T09:00:11Z GET /api/secrets/raw/A 200 ok\n2026-11-21T09:01:11Z POST /api/auth/login 401 token expired\n"
                         "2026-11-21T09:02:11Z GET /api/secrets/raw/B?path=/p 403 forbidden: no read permission"),
    ("scope_missing", "2026-11-21T09:00:11Z GET /api/secrets/raw/DB?env=prod&path=/p 403 not permitted to read this folder"),
]
SENTENCES = [
    ("The docs do not explain the Python batch job setup.", "docs_gap"),
    ("We could not find a tutorial for the operator.", "docs_gap"),
    ("We wish the access view showed every folder.", "feature_request"),
    ("There is no way to export the audit log yet.", "feature_request"),
    ("The pipeline started failing right after the switch.", "onboarding_friction"),
    ("We had to roll back by hand.", "onboarding_friction"),
    ("Security asked for an audit trail on every read.", "security_requirement"),
    ("Least privilege is a hard requirement.", "security_requirement"),
    ("The data team is on a release freeze until January.", "rollout_risk"),
    ("Nobody knows who owns which credential.", "rollout_risk"),
    ("Thanks, that call was useful.", None),
    ("We have about forty engineers.", None),
    ("Everything is hosted in one region.", None),
    ("Lunch is at noon.", None),
]


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0}


def _scan_eval(cases: list[tuple[str, list[tuple[str, str]]]]) -> dict[str, Any]:
    tp = fp = fn = kind_ok = 0
    wrong = []
    for text, want in cases:
        got = [(f.key, f.kind) for f in scan_text("sample.env", text)]
        for w in want:
            if w in got:
                tp += 1
                kind_ok += 1
            elif w[0] in [g[0] for g in got]:
                tp += 1
            else:
                fn += 1
        extra = [g for g in got if g[0] not in [w[0] for w in want]]
        fp += len(extra)
        if sorted(got) != sorted(want):
            wrong.append({"line": text if len(text) < 60 and "p_" not in text else text[:18] + "…", "want": want, "got": got})
    return {**_prf(tp, fp, fn), "cases": len(cases), "kind_accuracy": round(kind_ok / max(1, tp), 3), "wrong": wrong}


def _risk_eval() -> dict[str, Any]:
    base = {"owners": [["", "team"]], "history": [], "env_dump": {"label": "env:h", "env": "prod", "text": ""}}
    rows = []
    for name, spec, level, rotation in RISK_CASES:
        c = {**base, **spec}
        g = build_groups(c)
        top = max(g, key=lambda x: x["score"]) if g else None
        rows.append({"case": name, "want": f"{level}/{rotation}", "got": f"{top['level']}/{top['rotation']}" if top else "none",
                     "ok": bool(top) and top["level"] == level and top["rotation"] == rotation})
    return {"cases": len(rows), "passed": sum(r["ok"] for r in rows), "rows": rows}


def _diag_eval() -> dict[str, Any]:
    wrong = []
    for truth, log in LOGS:
        got = diagnose(log)["cause"]
        if got != truth:
            wrong.append({"truth": truth, "got": got})
    return {"cases": len(LOGS), "accuracy": round(1 - len(wrong) / len(LOGS), 3), "wrong": wrong}


def _friction_eval() -> dict[str, Any]:
    tp = fp = fn = 0
    wrong = []
    for s, truth in SENTENCES:
        got = [i["category"] for i in extract_rules([{"id": "X", "date": "2026-12-01", "side": "customer", "who": "t", "text": s}])]
        got_c = got[0] if got else None
        tp += bool(truth) and got_c == truth
        fp += bool(got_c) and got_c != truth
        fn += bool(truth) and got_c != truth
        if got_c != truth:
            wrong.append({"text": s, "want": truth, "got": got_c})
    return {**_prf(tp, fp, fn), "cases": len(SENTENCES), "wrong": wrong}


def mutations() -> list[dict[str, Any]]:
    out = []
    ald = CUSTOMERS["alder"]
    base = build_plan(ald)
    secret = next(f for f in scan_customer(ald)["repo"] if f.kind == "stripe_live").value

    def case(name: str, expect_ready: bool, c: dict[str, Any], plan: dict[str, Any], log: list[str] | None = None) -> None:
        res = validate(c, plan, log=log)
        out.append({"case": name, "expect_ready": expect_ready, "ready": res["ready"], "failing": res["failing"],
                    "ok": res["ready"] == expect_ready})

    case("clean customer, untouched plan", True, ald, base)
    p = copy.deepcopy(base)
    p["manifest"][0]["sources"].append(secret)
    case("a raw secret value leaks into the manifest", False, ald, p)
    p = copy.deepcopy(base)
    p["manifest"] = p["manifest"][1:]
    case("one secret dropped from the manifest", False, ald, p)
    p = copy.deepcopy(base)
    p["rotation"] = [s for s in p["rotation"] if not s["path"].endswith("AWS_ACCESS_KEY_ID")]
    case("a rotation step removed", False, ald, p)
    p = copy.deepcopy(base)
    p["rotation"] = list(reversed(p["rotation"]))
    case("rotation order reversed (deploy credential first)", False, ald, p)
    p = copy.deepcopy(base)
    p["patches"] = p["patches"][1:]
    case("a patch removed, the secret would stay in the tree", False, ald, p)
    c = copy.deepcopy(ald)
    c["files"]["scripts/extra.sh"] = f"export GITHUB_TOKEN={v('gh', 'p_', 'Wq7Zx2KwN9vTb4MpR5cYdH1JfA8sGe3Uo6Xk')}\n"
    c["tracked"].append("scripts/extra.sh")
    case("a new secret appears that the plan does not know", False, c, base)
    c = copy.deepcopy(ald)
    c["identity_scope"] = ["/platform"]
    case("pipeline identity scoped too narrowly", False, c, base)
    case("recorded fetches half failing", False, ald, base, log=["2026-11-30T09:00:11Z GET /x 200 ok", "2026-11-30T09:01:11Z GET /y 403 no"] * 5)
    br = CUSTOMERS["brightwave"]
    bp = build_plan(br)
    p = copy.deepcopy(bp)
    url = next(i for i, s in enumerate(p["rotation"]) if s["path"] == "/web/DATABASE_URL")
    pw = next(i for i, s in enumerate(p["rotation"]) if s["path"] == "/data/WAREHOUSE_PASSWORD")
    p["rotation"][url], p["rotation"][pw] = p["rotation"][pw], p["rotation"][url]
    case("connection string rotated before the password it embeds", False, br, p)
    case("sprawling customer, untouched plan", True, br, bp)
    return out


def run() -> dict[str, Any]:
    scan = _scan_eval(LINES)
    limits = _scan_eval(KNOWN_MISSES)
    risk, diag, fric = _risk_eval(), _diag_eval(), _friction_eval()
    muts = mutations()
    false_ready = sum(1 for m in muts if m["ready"] and not m["expect_ready"])
    orders = [not order_problems(build_plan(c)["manifest"], [s["path"] for s in build_plan(c)["rotation"]]) for c in CUSTOMERS.values()]
    gate = (scan["f1"] >= 0.9 and scan["kind_accuracy"] >= 0.9 and risk["passed"] == risk["cases"] and diag["accuracy"] >= 0.85
            and fric["f1"] >= 0.85 and false_ready == 0 and all(m["ok"] for m in muts) and all(orders))
    return {"scan": scan, "known_limits": limits, "risk": risk, "diagnosis": diag, "friction": fric,
            "validator": {"cases": len(muts), "passed": sum(m["ok"] for m in muts), "false_ready": false_ready, "rows": muts},
            "rotation_orders_valid": f"{sum(orders)}/{len(orders)}", "gate_pass": gate,
            "note": "Cases were written next to the rules; this guards regressions, it does not benchmark. Known limits are "
                    "in the corpus and reported, not hidden."}


if __name__ == "__main__":
    r = run()
    print(json.dumps({k: v for k, v in r.items() if k != "validator"}, indent=1, default=str)[:3000])
    for m in r["validator"]["rows"]:
        print(("ok  " if m["ok"] else "FAIL"), m["case"], m["failing"])
    raise SystemExit(0 if r["gate_pass"] else 1)
