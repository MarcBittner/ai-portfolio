import pytest

from branchenv.plan import BUDGET_USD, PlanError, Request, plan, safe_request

PRICING = Request("feature/value", ("services/pricing/model.py",))


def modes(p):
    return {s["name"]: s["mode"] for s in p["services"]}


def test_changed_service_and_its_callers_are_copied_the_rest_shared():
    m = modes(plan(PRICING))
    assert [n for n, v in m.items() if v == "branch copy"] == ["web", "api", "pricing"]
    assert m["vault"] == m["lending"] == m["search"] == "shared staging"


def test_shared_library_change_copies_everything():
    assert set(modes(plan(Request("x", ("libs/money.py",)))).values()) == {"branch copy"}


def test_migration_runs_on_own_database_after_masking():
    steps = {s["name"]: s for s in plan(Request("x", ("db/migrations/1.sql",)))["steps"]}
    assert steps["Migrate"]["start"] >= steps["Mask"]["start"] + steps["Mask"]["seconds"]
    assert steps["Services"]["start"] >= steps["Migrate"]["start"]


def test_seed_data_skips_masking_and_is_cheaper():
    seed = plan(Request("x", ("services/web/a.ts",), data="seed"))
    clone = plan(Request("x", ("services/web/a.ts",)))
    assert "Mask" not in [s["name"] for s in seed["steps"]]
    assert seed["cost"]["total"] < clone["cost"]["total"]
    assert clone["cost"]["total"] < clone["cost"]["full_copy_total"]


@pytest.mark.parametrize("req,rule", [
    (Request("x", ("services/api/a.py",), data="raw-clone"), "RAW-DATA"),
    (Request("x", ("services/api/a.py",), requester="agent", hours=12), "TTL-CAP"),
    (Request("x", ("libs/a.py",), hours=72), "BUDGET"),
])
def test_guardrails_block_and_safe_request_passes(req, rule):
    p = plan(req)
    assert not p["allowed"] and rule in [f["rule"] for f in p["findings"]]
    safe = plan(safe_request(req))
    assert safe["allowed"] and safe["cost"]["total"] <= BUDGET_USD


@pytest.mark.parametrize("bad", [Request("bad name!", ("a",)), Request("x", ()), Request("x", ("a",), hours=0),
                                 Request("x", ("a",), requester="root")])
def test_bad_requests_are_refused(bad):
    with pytest.raises(PlanError):
        plan(bad)
