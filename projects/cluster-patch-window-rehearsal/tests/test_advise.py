import json
from pathlib import Path

import pytest
from build import app, budget, etcd, local_volume, node, pod

from patchwindow import advise
from patchwindow.advise import Request, rehearse
from patchwindow.cluster import DumpError, Site, read_dump, slim
from patchwindow.drain import OpError
from patchwindow.sample import sample_objects, sample_request

SAMPLE = sample_objects()


def run(**change):
    return rehearse(SAMPLE, Request(**{**sample_request(), **change}))


def problem(result, key):
    return next(p for p in result["problems"] if p["object"] == key)


def fix(result, key, starts):
    return next(f for f in problem(result, key)["fixes"] if f["label"].startswith(starts))


def all_fixes():
    ops = []
    for key, label in (("scada/historian-db", "Get historian-db-2"), ("scada/iccp-link", "Run 2 copies"),
                       ("adms/power-flow", "Stop training-simulator")):
        ops += fix(run(ops=ops), key, label)["ops"]
    return ops


def test_as_it_is_the_window_hangs_and_part_of_it_is_safe():
    r = run()
    assert r["verdict"]["level"] == "part"
    assert r["safe"] == ["cp-1", "cp-2", "cp-3", "wrk-3", "cmp-2"]
    assert {p["object"]: p["nodes"] for p in r["problems"]} == {
        "scada/historian-db": ["wrk-1", "wrk-2"], "scada/iccp-link": ["wrk-2"], "adms/power-flow": ["cmp-1"]}
    assert "historian-db-2" in problem(r, "scada/historian-db")["why"]


def test_applying_the_offered_fixes_makes_the_whole_window_safe():
    r = run(ops=all_fixes())
    assert r["verdict"]["level"] == "go" and len(r["safe"]) == 8 and r["problems"] == []
    assert r["placements"] >= 10


def test_a_fix_that_frees_no_node_alone_says_who_still_holds_it():
    f = fix(run(), "scada/iccp-link", "Run 2 copies")
    assert f["then"] == "5 of 8 nodes are then safe. wrk-2 is still held by historian-db."


def test_a_change_that_was_never_tried_is_not_called_useless(monkeypatch):
    monkeypatch.setattr(advise, "BUDGET_SECONDS", 0)
    monkeypatch.setattr(advise, "PLACEMENT_SECONDS", 0)
    r = run()
    assert r["problems"] and all(p["untried"] and not p["fixes"] for p in r["problems"])
    monkeypatch.undo()
    assert not any(p["untried"] for p in run()["problems"])


def test_order_matters_for_a_service_that_would_move_twice():
    ops = [o for o in all_fixes() if o["op"] != "order"]
    assert problem(run(ops=ops), "adms/power-flow")["seconds"] == 600
    r = run(ops=all_fixes())
    assert r["order"].index("cmp-2") < r["order"].index("cmp-1")
    assert next(s for s in r["services"] if s["id"] == "adms/power-flow")["down"] == 300


def test_the_guided_path_button_by_button():
    ops, counts = [], []
    for label in ("Get historian-db-2 Ready before the window", "Run 2 copies of iccp-link for the window",
                  "Stop training-simulator for the window and drain cmp-2 before cmp-1"):
        [f] = [f for p in run(ops=ops)["problems"] for f in p["fixes"] if f["label"] == label]
        ops += f["ops"]
        counts.append(len(run(ops=ops)["safe"]))
        assert f["then"].startswith(f"{counts[-1]} of 8 nodes are then safe.")
    assert counts == [6, 7, 8]


def test_a_fix_that_does_not_help_is_not_offered():
    tried = problem(run(), "adms/power-flow")["tried"]
    assert any("2 copies" in t["label"] and "Insufficient memory" in t["why"] for t in tried)


def test_the_customers_agreement_changes_the_advice():
    agreed = {**sample_request()["agreed"], "adms/power-flow": 20}
    assert all(p["object"] != "adms/power-flow" for p in run(agreed=agreed)["problems"])


def test_a_shorter_window_drops_nodes_from_the_end():
    r = run(ops=all_fixes(), end="02:45")
    assert r["verdict"]["level"] == "part"
    assert r["safe"] == r["order"][:len(r["safe"])]
    assert {p["kind"] for p in r["problems"]} == {"late"}


def test_window_over_midnight():
    assert run(ops=all_fixes(), start="23:00", end="02:00")["verdict"]["level"] == "go"


def test_lost_node_stops_the_workers_and_its_return_frees_them():
    ops = all_fixes()
    done = [{"node": n, "event": "back"} for n in ("cp-1", "cp-2", "cp-3")]
    lost = run(ops=ops, progress=[*done, {"node": "wrk-1", "event": "lost", "at": 70}])
    assert lost["safe"] == ["cmp-2", "cmp-1"]
    assert lost["end"] <= lost["limit"]
    assert "Insufficient cpu" in problem(lost, "oms/outage-api")["why"]
    held = problem(lost, "scada/historian-db")
    assert held["nodes"] == ["wrk-2", "wrk-3"] and "wrk-1" in held["why"] and held["fixes"] == []
    # Back at 90, historian ready at 94. Two workers of 17 min, then 12.5 min each: 111, 128, 140.5, 153. The limit is 150.
    back = run(ops=ops, progress=[*done, {"node": "wrk-1", "event": "lost", "at": 70},
                                  {"node": "wrk-1", "event": "returned", "at": 90}])
    assert back["safe"] == ["wrk-2", "wrk-3", "cmp-2"]  # the lost time costs the last node
    assert problem(back, "cmp-1")["kind"] == "late"


def test_lost_control_plane_node_protects_quorum():
    r = run(progress=[{"node": "cp-1", "event": "lost", "at": 30}])
    assert "cp-2" not in r["safe"] and "cp-3" not in r["safe"]
    assert any(p["kind"] == "quorum" for p in r["problems"])


def test_progress_that_cannot_have_happened_is_refused():
    for progress in ([{"node": "cp-1", "event": "returned", "at": 10}], [{"node": "nope", "event": "back"}],
                     [{"node": "cp-1", "event": "back", "at": 0}],
                     [{"node": "cp-1", "event": "back"}, {"node": "cp-1", "event": "back"}], [{"node": "wrk-1", "event": "back"}]):
        with pytest.raises(OpError):
            run(progress=progress)


def test_unknown_names_in_a_fix_are_refused():
    for op in ({"op": "scale", "id": "x/y", "to": 1}, {"op": "repair", "pod": "x/y"},
               {"op": "scale", "id": "scada/historian-db", "to": 4}, {"op": "order", "node": "cp-1", "before": "zz"}):
        with pytest.raises(OpError):
            run(ops=[op])


def test_copies_on_one_node_get_a_budget():
    objects = [node("a"), node("b"), *app("tiles", ["a", "a"])]
    r = rehearse(objects, Request())
    f = fix(r, "ops/tiles", "Add a budget")
    assert rehearse(objects, Request(ops=f["ops"]))["verdict"]["level"] == "go"
    assert "kubectl -n ops create poddisruptionbudget tiles-window --selector=app=tiles --min-available=1" in \
        rehearse(objects, Request(ops=f["ops"]))["runbook"]


def test_bare_pod_is_deleted_first():
    r = rehearse([node("a"), node("b"), node("c"), *app("api", ["b", "c"]), pod("shell", 0, "a", kind=None)], Request())
    assert r["safe"] == ["b", "c"]
    [f] = r["problems"][0]["fixes"]
    assert f["ops"] == [{"op": "delete_pod", "pod": r["problems"][0]["object"]}] and f["then"] == "3 of 3 nodes are then safe."


def test_a_fix_that_uncovers_the_next_problem_is_offered_and_says_so():
    # With the bare pod gone, a is drained, both copies of api sit on b, and b then takes them down together.
    objects = [node("a"), node("b"), *app("api", ["a", "b"]), pod("shell", 0, "a", kind=None)]
    [f] = rehearse(objects, Request())["problems"][0]["fixes"]
    assert "uncovers the next problem: api" in f["then"]
    nxt = rehearse(objects, Request(ops=f["ops"]))
    more = fix(nxt, "ops/api", "Add a budget")
    assert rehearse(objects, Request(ops=f["ops"] + more["ops"]))["verdict"]["level"] == "go"


def test_node_already_notready_is_left_out():
    r = rehearse([node("a"), node("b"), node("c", ready=False), *app("api", ["a", "b"])], Request())
    assert r["order"] == ["a", "b"] and any("c is NotReady" in n for n in r["notes"])


def test_sick_etcd_member_leaves_only_that_node():
    ms = ["m1", "m2", "m3"]
    r = rehearse([*[node(m) for m in ms], etcd("m1"), etcd("m2", ready=False), etcd("m3")], Request())
    assert r["safe"] == ["m2"]


def test_runbook_has_only_the_safe_nodes_and_undoes_the_changes():
    text = run()["runbook"]
    assert "kubectl drain cp-1" in text and "kubectl drain wrk-1 " not in text
    text = run(ops=all_fixes())["runbook"]
    assert text.index("scale deployment/iccp-link --replicas=2") < text.index("kubectl drain cp-1") \
        < text.index("scale deployment/iccp-link --replicas=1")
    assert "scale deployment/training-simulator --replicas=1" in text


def test_the_gate_between_two_nodes_can_be_met_while_a_pod_is_broken():
    # historian-db shows 2/3 all night, so "wait until every READY column is full" would never end.
    text = run()["runbook"]
    assert "full again" not in text and "no READY count is lower than before this drain" in text


def test_runbook_says_it_is_not_a_script():
    # Run as a script it would drain and uncordon every node without patching one.
    assert "not a script" in run()["runbook"].splitlines()[0]


def test_slim_keeps_the_answer_and_drops_the_secrets():
    text = (Path(__file__).parent.parent / "src/patchwindow/sample.yaml").read_text()
    full = read_dump(text)
    for o in full:
        if o["kind"] == "Pod":
            o["spec"]["containers"][0]["env"] = [{"name": "DB_PASSWORD", "value": "hunter2"}]
    small = slim(full)
    assert "hunter2" not in json.dumps(small) and "image" not in json.dumps(small)
    assert slim(small) == small
    assert rehearse(small, Request(**sample_request()))["safe"] == run()["safe"]


@pytest.mark.parametrize("text,says", [
    ("{", "not YAML"), ("just words", "No nodes"), ("a: [1", "not YAML"), ("kind: Pod\nmetadata: 3\n", "Could not read Pod"),
    ("kind: Node\nmetadata: {name: a}\nstatus: 7\n", "Could not read Node"),
    ("kind: Node\nmetadata: {name: 'a; rm -rf /'}\nstatus: {allocatable: {cpu: 1}}\n", "not a Kubernetes name")])
def test_bad_dumps_say_what_is_wrong(text, says):
    with pytest.raises(DumpError, match=says):
        Site(slim(read_dump(text)))


def test_odd_values_deep_in_a_pod_are_a_dump_error():
    bad = pod("api", 0, "a")
    bad["spec"]["tolerations"] = "yes"
    with pytest.raises(DumpError):
        rehearse([node("a", taints=[{"key": "k", "effect": "NoSchedule"}]), node("b"), bad], Request())


def test_volumes_pinned_to_the_node_need_an_agreement():
    r = rehearse([node("a"), node("b"), *app("db", ["a"], kind="StatefulSet", claim="d"), *local_volume("d", "a"),
                  budget("db", maxUnavailable=1)], Request())
    [p] = r["problems"]
    assert [f["ops"][0]["op"] for f in p["fixes"]] == ["agree"] and "volume" in p["why"]
