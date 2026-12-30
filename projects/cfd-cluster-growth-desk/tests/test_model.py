from growthdesk import artifacts, model
from growthdesk.model import Cluster


def failing(rung):
    return {g["key"] for g in rung["gates"] if not g["ok"]}


def test_today_passes_and_the_target_names_what_breaks():
    rows = {r["nodes"]: r for r in model.ladder(Cluster())}
    assert rows[50]["go"]
    assert failing(rows[250]) == {"ips", "quota", "network", "storage", "files"}


def test_fix_passes_every_rung_and_each_change_is_needed():
    found = model.fix(Cluster())
    plan = Cluster(**found["plan"])
    assert found["found"] and model.passes(plan)
    start = Cluster()
    for key, value in plan.model_dump().items():
        if value != getattr(start, key) and key != "storage_mb_per_tib":
            undo = {key: getattr(start, key)}
            if key == "storage_gib":
                undo["storage_mb_per_tib"] = start.storage_mb_per_tib
            assert not model.passes(plan.model_copy(update=undo)), key


def test_no_fix_is_reported_when_none_exists():
    assert model.fix(Cluster(bytes_per_cell=100_000))["found"] is False


def test_files_carry_the_plan():
    plan = Cluster(**model.fix(Cluster())["plan"])
    out = artifacts.files(plan)
    assert "MaxCount: 250" in out["cluster-config.yaml"]
    assert f"PerUnitStorageThroughput: {plan.storage_mb_per_tib}" in out["cluster-config.yaml"]
    assert "STOP" not in out["runbook.md"]
