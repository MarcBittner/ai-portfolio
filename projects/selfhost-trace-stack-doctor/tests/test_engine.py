import json

import yaml

from stackdoctor import data, engine


def ids(found):
    return {f["id"] for f in found}


def test_healthy_compose_has_no_findings():
    assert engine.audit(data.get("healthy")["compose"]) == []


def test_broken_compose_finds_each_planted_fault():
    found = engine.audit(data.get("broken")["compose"])
    assert {"REDIS_EVICTION", "EVENTS_NOT_PERSISTED", "PORT_PUBLIC", "NO_VOLUME", "SECRET_WEAK", "IMAGE_UNPINNED", "NO_LIMITS",
            "URL_LOCALHOST", "NO_HEALTHCHECK"} <= ids(found)
    assert found[0]["severity"] == "high"


def test_patch_is_audited_on_its_own_text():
    out = engine.generate(data.get("broken")["compose"])
    assert out["status"] == "needs-customer"
    assert ids(out["findings"]) == {"URL_LOCALHOST"}
    again = engine.validate(out["patch"])
    assert again["findings"] == out["findings"]


def test_patch_fixes_survive_reparse():
    doc = yaml.safe_load(engine.patch(data.get("broken")["compose"]))
    assert "noeviction" in doc["services"]["redis"]["command"]
    assert all(p.startswith("127.0.0.1:") for p in doc["services"]["clickhouse"]["ports"])
    assert doc["services"]["web"]["environment"]["SALT"] == "${SALT}"


def test_editing_the_patch_changes_the_verdict():
    text = engine.patch(data.get("broken")["compose"]).replace("noeviction", "allkeys-lru")
    assert "REDIS_EVICTION" in ids(engine.validate(text)["findings"])


def test_not_a_compose_file():
    assert ids(engine.audit("hello: [")) == {"PARSE"}
    assert ids(engine.audit("a: 1")) == {"PARSE"}


def test_encryption_key_must_be_real_hex():
    bad = "services:\n  worker:\n    image: x:1\n    environment: {ENCRYPTION_KEY: abc, S3_EVENT_UPLOAD_BUCKET: b}\n"
    assert "SECRET_WEAK" in ids(engine.audit(bad))
    good = bad.replace("abc", "0123456789abcdef" * 4)
    assert "SECRET_WEAK" not in ids(engine.audit(good))


def test_triage_confirms_only_what_the_config_supports():
    c = data.get("broken")
    out = {t["cause"]: t for t in engine.triage(c["logs"], engine.audit(c["compose"]))}
    assert out["QUEUE_KEYS_LOST"]["confirmed"] and out["QUEUE_KEYS_LOST"]["evidence"] == "REDIS_EVICTION"
    assert out["CLICKHOUSE_OOM"]["confirmed"]
    assert not out["TOO_MANY_PARTS"]["confirmed"] and "system.parts" in out["TOO_MANY_PARTS"]["next_step"]


def test_oom_not_confirmed_once_limits_exist():
    c = data.get("broken")
    fixed = engine.patch(c["compose"])
    out = {t["cause"]: t for t in engine.triage(c["logs"], engine.audit(fixed))}
    assert not out["CLICKHOUSE_OOM"]["confirmed"]


def test_capacity_math():
    plan = engine.capacity(data.get("grown")["profile"])
    now, tenx = plan["rows"]
    assert now["avg_eps"] == 463 and now["peak_eps"] == 1852
    assert now["workers"] == 13 and plan["short_now"] == 7
    assert tenx["workers"] == 124 and tenx["events_month"] == 12_000_000_000
    assert tenx["total_cost"] > now["total_cost"] * 9


def test_saturated_workers_confirmed_by_the_model_not_by_the_log():
    c = data.get("grown")
    tri = engine.triage(c["logs"], [], engine.capacity(c["profile"]))
    assert tri[0]["cause"] == "WORKER_SATURATED" and tri[0]["confirmed"]
    small = engine.capacity({**c["profile"], "running_tasks": 40})
    assert not engine.triage(c["logs"], [], small)[0]["confirmed"]


def test_artefacts_are_valid_and_consistent():
    plan = engine.capacity(data.get("grown")["profile"])
    a = engine.artefacts(plan)
    assert a["error_budget_minutes_30d"] == 43.2
    assert [m["options"]["thresholds"]["critical"] for m in a["monitors"][:2]] == [0.0144, 0.006]
    json.dumps(a["monitors"])
    assert "max_capacity       = 124" in a["terraform"] and "min_capacity       = 13" in a["terraform"]
    assert a["check"] == {"monitors_parse": True, "max_ge_min": True}
