import pytest

from patchday import plan
from patchday.files import PlanError, load


def ids(report):
    return {p["id"].split("-")[0] for p in report["problems"]}


def walk(files, *fixes):
    r = None
    for f in fixes:
        r = plan.apply(files, f)
        files = r["files"]
    return r


def test_sample_has_three_problems(files):
    r = plan.report(files)
    assert not r["go"] and ids(r) == {"locked", "waiting", "evicted"}


def test_the_way_to_go(files):
    one = walk(files, "retire")
    assert "Wed 15:00" in one["applied"] and "locked" not in ids(one["report"])
    two = walk(one["files"], "move")
    assert "Wed 06:00" in two["applied"] and "waiting" not in ids(two["report"])
    three = walk(two["files"], "evict")
    assert ids(three["report"]) == {"stalled"}
    # Waiting longer only moves the failure, so it is not offered here.
    assert [f["id"] for p in three["report"]["problems"] for f in p["fixes"]] == ["pause"]
    assert ids(walk(three["files"], "drain")["report"]) == {"no"}  # 48 nodes + 5 extra, 50 allowed
    four = walk(three["files"], "pause")
    assert four["report"]["go"] and four["report"]["rush"]["need"] == 453


def test_more_nodes_stop_at_the_quota(files):
    r = walk(files, "nodes")
    assert "max_count             = 50" in r["files"]["cluster"]
    assert "waiting" in ids(r["report"])
    assert "nodes" not in [f["id"] for p in r["report"]["problems"] for f in p["fixes"]]


def test_options_are_each_simulated(files):
    by = {o["fix"]: o for o in plan.report(files)["options"]}
    assert by[None]["waiting"] == by["spares"]["waiting"] > by["nodes"]["waiting"] > 0
    assert by["move"]["waiting"] == by["quota"]["waiting"] == 0
    for fix in ("nodes", "move", "quota", "spares"):
        s = walk(files, fix)["report"]["summary"]
        assert (s["waiting"]["peak"] if s["waiting"] else 0, s["peak_nodes"], s["cost"]) == (
            by[fix]["waiting"], by[fix]["nodes"], by[fix]["cost"])


def test_moving_the_last_store_keeps_the_old_servers_longer(edit):
    f = edit(release=("    live: 2026-03-11 14:00", "    live: 2026-03-10 22:00"))
    r = walk(f, "move")
    p = load(r["files"])
    assert p.retire_at >= max(x.live + x.within for x in p.platforms)


def test_pause_keeps_node_updates_out(files):
    r = walk(files, "pause")
    assert "not_allowed" in r["files"]["cluster"] and "evicted" not in ids(r["report"])


def test_delete_becomes_scale_to_zero(edit):
    f = edit(release=("how: scale-to-zero", "how: delete"))
    assert "delete" in ids(plan.report(f))
    assert "delete" not in ids(walk(f, "how")["report"])


def test_fleet_maximum(edit):
    f = edit(fleets=("maxReplicas: 2000", "maxReplicas: 900"))
    r = plan.report(f)
    # The lower of the two limits hides the node shortage until it is raised.
    assert "fleet has reached" in next(p for p in r["problems"] if p["id"] == "waiting")["why"]
    after = walk(f, "fleet-max")["report"]
    assert "nodes with" in next(p for p in after["problems"] if p["id"] == "waiting")["why"]


def test_edits_touch_only_their_line(files):
    out = walk(files, "retire")["files"]
    changed = [(a, b) for a, b in zip(files["release"].split("\n"), out["release"].split("\n"), strict=True) if a != b]
    assert changed == [("  at: 2026-03-10 23:00", "  at: 2026-03-11 15:00")]
    assert out["cluster"] == files["cluster"] and out["fleets"] == files["fleets"]


def test_twice_is_refused(files):
    done = walk(files, "retire")["files"]
    with pytest.raises(PlanError, match="already"):
        plan.apply(done, "retire")


def test_run_sheet_removes_the_autoscaler_first(files):
    assert plan.run_sheet(files)["go"] is False
    done = walk(files, "retire", "move", "evict", "pause")["files"]
    text = plan.run_sheet(done)["text"]
    line = next(x for x in text.split("\n") if "--replicas=0" in x)
    assert line.index("delete fleetautoscaler match-4-1-3") < line.index("scale fleet match-4-1-3")
    assert "Wed 15:45" in text and "Decision: GO" in text


def test_run_sheet_without_autoscalers(files):
    docs = [d.replace("replicas: 700", "replicas: 1000") for d in files["fleets"].split("---\n") if "FleetAutoscaler" not in d]
    text = plan.run_sheet({**files, "fleets": "---\n".join(docs)})["text"]
    assert "fleetautoscaler" not in text and "kubectl scale fleet match-4-1-3 -n game --replicas=0" in text


def test_run_sheet_starts_the_servers_for_the_first_rush(files):
    text = plan.run_sheet(walk(files, "retire", "move", "evict", "pause")["files"])["text"]
    line = next(x for x in text.split("\n") if '"minReplicas":453' in x)
    assert "Tue 16:00" in line and "fleetautoscaler match-4-2-0" in line
    # 909 old matches + 453 new servers leave 30 of 1,392 places for spare old servers.
    assert '"bufferSize":30' in next(x for x in text.split("\n") if "patch fleetautoscaler match-4-1-3" in x)
