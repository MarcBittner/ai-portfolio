import json

from sprawl.classify import build_groups
from sprawl.data import CUSTOMERS, PGS, v
from sprawl.diagnose import diagnose
from sprawl.feedback import across_customers, extract_rules
from sprawl.plan import build_plan, rotation_order
from sprawl.rollout import rollout
from sprawl.scan import fingerprint, scan_customer, scan_text
from sprawl.validate import order_problems, poc_rate, validate

PW = v("Hq7", "Lm2ZxV9nKr4")


def test_scanner_masks_and_ignores_placeholders():
    text = (f"DATABASE_URL={PGS}app:{PW}@db:5432/x\nAPI_TOKEN=${{API_TOKEN}}\nJWT_SECRET=<generate-me>\n"
            f"STRIPE_API_KEY=sk_test_changeme\nDATABASE_URL2={PGS}user:pass@localhost/x\n")
    found = scan_text(".env", text)
    assert [(f.key, f.kind) for f in found] == [("DATABASE_URL", "db_url")]
    assert PW not in json.dumps([f.public() for f in found]) and found[0].fp == fingerprint(PW)


def test_k8s_base64_values_are_decoded_and_cloud_secret_key_named_by_prefix():
    c = CUSTOMERS["alder"]
    kinds = {(f.file, f.key): f.kind for f in scan_customer(c)["repo"]}
    assert kinds[("k8s/prod/secret.yaml", "STRIPE_API_KEY")] == "stripe_live"
    assert kinds[(".github/workflows/deploy.yml", "AWS_SECRET_ACCESS_KEY")] == "aws_secret_key"


def test_history_only_secret_is_exposed_and_flagged_for_revoke():
    g = {x["path"]: x for x in build_groups(CUSTOMERS["brightwave"])}["/platform/SSH_PRIVATE_KEY"]
    assert g["rotation"] == "required" and not g["import"]
    assert any(r["code"] == "history" and "still readable" in r["detail"] for r in g["reasons"])


def test_same_value_in_two_places_is_reuse_and_embedded_password_orders_first():
    groups = {x["path"]: x for x in build_groups(CUSTOMERS["brightwave"])}
    assert any(r["code"] == "reuse" for r in groups["/web/DATABASE_URL"]["reasons"])
    order = [s["path"] for s in rotation_order(list(groups.values()))["order"]]
    assert order.index("/data/WAREHOUSE_PASSWORD") < order.index("/web/DATABASE_URL")


def test_deploy_credentials_rotate_last_for_every_customer():
    for c in CUSTOMERS.values():
        plan = build_plan(c)
        order = [s["path"] for s in plan["rotation"]]
        deploy = [m["path"] for m in plan["manifest"] if m["deploy_credential"] and m["rotation"] != "none"]
        assert deploy and set(order[-len(deploy):]) == set(deploy)
        assert not order_problems(plan["manifest"], order) and not plan["cyclic"]


def test_manifest_never_holds_a_value():
    for c in CUSTOMERS.values():
        blob = json.dumps(build_plan(c)["manifest"])
        scans = scan_customer(c)
        assert all(f.value not in blob for fs in scans.values() for f in fs)


def test_clean_and_sprawling_customers_are_ready_the_broken_one_is_blocked():
    assert validate(CUSTOMERS["alder"])["ready"] and validate(CUSTOMERS["brightwave"])["ready"]
    bad = validate(CUSTOMERS["cinder"])
    assert not bad["ready"] and bad["failing"] == ["identity_scope", "poc_fetch"]
    assert poc_rate(CUSTOMERS["cinder"]["poc_log"]) == (10, 20)


def test_cinder_diagnosis_names_scope_and_quotes_the_call_note():
    c = CUSTOMERS["cinder"]
    d = diagnose("\n".join(c["poc_log"]), c["notes"])
    assert d["cause"] == "scope_missing" and "/ledger" in d["affected"][0]
    assert d["note"]["id"] == "C2" and "platform folder" in d["note"]["quote"]
    assert diagnose("poll timeout")["cause"] == "healthy"
    assert diagnose("2026-11-21T09:00:11Z GET /x 418 teapot")["cause"] == "inconclusive"


def test_rollout_flags_stalled_not_started_and_recommitted_secret():
    r = rollout(CUSTOMERS["brightwave"])
    states = {t["team"]: t["state"] for t in r["teams"]}
    assert states == {"data": "not started", "platform": "stalled", "web": "in progress"}
    assert [x["commit"] for x in r["regressions"]] == ["7d6c5b4"]
    assert not rollout(CUSTOMERS["alder"])["unknown_ledger_paths"]
    assert all(not rollout(c)["unknown_ledger_paths"] for c in CUSTOMERS.values())


def test_friction_items_quote_customers_only_and_repeat_across_customers():
    items = extract_rules(CUSTOMERS["alder"]["notes"])
    assert {i["category"] for i in items} >= {"docs_gap", "security_requirement"}
    assert all(i["quote"] in " ".join(n["text"] for n in CUSTOMERS["alder"]["notes"]) for i in items)
    rep = {t["topic"]: t["customers"] for t in across_customers()["repeated"]}
    assert rep["audit_log"] == ["alder", "brightwave"]
