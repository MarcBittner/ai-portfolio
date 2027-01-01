"""The rule, on cases worked out by hand.

Batch memory in the sample: 8192 tokens x 160 kB / 1024 = 1280 MB fits in 4096 MB;
32768 tokens x 160 kB / 1024 = 5120 MB does not.
"""

import pytest

from cachegate.buildfile import declare
from cachegate.gate import Tree, check, ordinary, sample


def tree(build: str, files: dict[str, str], **env: str) -> Tree:
    return Tree({"BUILD": build, **files}, env)


def one(run: str = "a.py", **lists: list[str]) -> str:
    extra = "".join(f", {k} = {v!r}" for k, v in lists.items())
    return f'action(name = "a", run = "{run}", outputs = ["o"]{extra})\n'


def verdict(main: Tree, change: Tree, name: str = "a") -> dict:
    return next(t for t in check(main, change)["targets"] if t["name"] == name)


def copy(path: str) -> str:
    return f'open("o", "w").write(open("{path}").read())'


@pytest.fixture(scope="module")
def first():
    return check(*sample())


def test_the_sample_is_green_from_the_cache_and_red_when_it_runs(first):
    got = {t["name"]: (t["cached"], t["served"]["status"], t["real"]["status"], t["verdict"]) for t in first["targets"]}
    assert got == {
        "route_table": (True, "ok", "ok", "wrong"),
        "gateway_config": (True, "ok", "ok", "wrong"),
        "gateway_test": (True, "ok", "failed", "wrong"),
        "client_sdk": (True, "ok", "ok", "share"),
        "error_docs": (False, "ok", "ok", "share"),
        "edge_bundle": (True, "ok", "ok", "hold"),
        "image_manifest": (True, "ok", "ok", "unstable"),
    }
    assert first["safe_to_merge"] is False


def test_the_hidden_failure_names_the_number_and_the_file(first):
    t = next(t for t in first["targets"] if t["name"] == "gateway_test")
    assert "needs 5120 MB, the KV cache has 4096 MB" in t["real"]["message"]
    assert t["asked_key"] == t["main_key"]
    assert [(f["kind"], f["name"], f["changed"]) for f in t["undeclared"]] == [("file", "config/limits.json", True)]


def test_a_listed_folder_is_an_input_and_the_wrong_answer_travels(first):
    by = {t["name"]: t for t in first["targets"]}
    assert ("folder", "routes/") in {(f["kind"], f["name"]) for f in by["route_table"]["undeclared"]}
    assert by["gateway_config"]["undeclared"] == []
    assert by["gateway_config"]["because_of"] == ["route_table"]
    assert by["gateway_config"]["real_key"] != by["gateway_config"]["asked_key"]


def test_declaring_the_inputs_turns_the_hidden_failure_into_a_visible_one(first):
    main, change = sample()
    for t in first["targets"]:
        change.files["BUILD"] = declare(change.files["BUILD"], t["name"], t["add"])
    second = check(main, change)
    got = {t["name"]: (t["cached"], t["verdict"]) for t in second["targets"]}
    assert got["gateway_test"] == (False, "failed")
    assert got["route_table"] == got["gateway_config"] == got["edge_bundle"] == (False, "share")
    assert [t["name"] for t in second["targets"] if t["served"]["status"] == "failed"] == ["gateway_test"]

    change.files["config/limits.json"] = main.files["config/limits.json"]
    third = check(main, change)
    left = {t["name"]: t["verdict"] for t in third["targets"] if t["verdict"] != "share"}
    assert left == {"image_manifest": "unstable"}
    assert third["safe_to_merge"] is True


def test_an_undeclared_file_that_did_not_change_is_right_only_by_luck():
    main = tree(one(), {"a.py": copy("x"), "x": "1"})
    got = verdict(main, main)
    assert (got["cached"], got["verdict"], got["undeclared"][0]["changed"]) == (True, "hold", False)


def test_a_missing_file_is_an_input_too():
    script = 'import os\nopen("o", "w").write("custom" if os.path.exists("override") else "default")'
    main = tree(one(), {"a.py": script})
    change = tree(one(), {"a.py": script, "override": ""})
    got = verdict(main, change)
    assert got["verdict"] == "wrong"
    before = verdict(main, main)
    assert [(f["kind"], f["name"]) for f in before["undeclared"]] == [("absent", "override")]
    fixed = one(inputs=["override"])
    assert verdict(tree(fixed, main.files | {"BUILD": fixed}), tree(fixed, change.files | {"BUILD": fixed}))[
        "verdict"
    ] == "share"


def test_an_undeclared_variable_differs_between_two_machines():
    files = {"a.py": 'import os\nopen("o", "w").write(os.getenv("REGION", "none"))'}
    got = verdict(tree(one(), files, REGION="us"), tree(one(), files, REGION="eu"))
    assert got["verdict"] == "wrong"
    assert got["undeclared"] == [{"kind": "variable", "name": "REGION", "changed": True, "add": ["env", "REGION"]}]
    b = one(env=["REGION"])
    got = verdict(tree(b, files, REGION="us"), tree(b, files, REGION="eu"))
    assert (got["cached"], got["verdict"]) == (False, "share")


@pytest.mark.parametrize(
    ("script", "cause"),
    [
        ('import time\nopen("o", "w").write(str(time.time()))', ["clock"]),
        ('open("o", "w").write(" ".join({"chat", "embed", "rerank", "tts", "asr", "image"}))', ["order"]),
        ('import random\nopen("o", "w").write(str(random.random()))', ["chance"]),
        ('import time\nopen("o", "w").write(str(time.time()) + str({*"abcdefgh"}))', ["clock", "order"]),
    ],
)
def test_the_cause_of_an_unstable_result_is_found_by_experiment(script, cause):
    t = tree(one(), {"a.py": script})
    got = verdict(t, t)
    assert (got["verdict"], got["unstable_because"]) == ("unstable", cause)


def test_a_test_that_passes_and_fails_on_the_same_inputs_is_unstable_not_failed():
    script = 'import time\nassert time.localtime().tm_yday % 2 == 0, "odd day"'
    b = 'test(name = "a", run = "a.py")'
    got = verdict(tree(b, {"a.py": script}), tree(b, {"a.py": script}))
    assert got["verdict"] == "unstable"


def test_a_declared_change_is_a_miss_and_a_declared_but_unread_file_costs_one():
    b = one(inputs=["x", "y"])
    files = {"a.py": copy("x"), "x": "1", "y": "1"}
    got = verdict(tree(b, files), tree(b, files | {"y": "2"}))
    assert (got["cached"], got["verdict"], got["unread"]) == (False, "share", ["y"])


def test_reading_a_built_file_without_the_dep_is_found_and_the_fix_is_the_dep():
    b = one() + 'action(name = "b", run = "b.py", outputs = ["p"])\n'
    files = {"a.py": copy("x"), "x": "1", "b.py": 'open("p", "w").write(open("o").read())'}
    got = verdict(tree(b, files), tree(b, files), "b")
    assert got["undeclared"] == [{"kind": "file", "name": "o", "changed": False, "add": ["deps", "a"]}]


def test_an_imported_helper_is_an_input():
    files = {"a.py": 'from lib.size import N\nopen("o", "w").write(N)', "lib/size.py": 'N = "1"'}
    got = verdict(tree(one(), files), tree(one(), files | {"lib/size.py": 'N = "2"'}))
    assert got["verdict"] == "wrong"
    assert [f["name"] for f in got["undeclared"]] == ["lib/size.py"]


def test_a_failure_is_not_put_in_the_cache_and_what_needs_it_does_not_run():
    b = one() + 'test(name = "t", run = "t.py", deps = ["a"])\n'
    files = {"a.py": "raise SystemExit('broken')", "t.py": "pass"}
    main = tree(b, files)
    got = {t["name"]: (t["cached"], t["verdict"]) for t in check(main, main)["targets"]}
    assert got == {"a": (False, "failed"), "t": (False, "blocked")}


def test_a_read_outside_the_workspace_is_held():
    s = 'try:\n    open("/etc/hostname")\nexcept OSError:\n    pass\nopen("o", "w").write("1")'
    t = tree(one(), {"a.py": s})
    got = verdict(t, t)
    assert got["verdict"] == "hold"
    assert got["undeclared"] == [{"kind": "outside", "name": "/etc/hostname", "changed": False, "add": None}]


def test_the_quick_look_agrees_with_the_full_check(first):
    quick = ordinary(*sample())
    assert [(t["name"], t["cached"], t["served"]["status"]) for t in quick["targets"]] == [
        (t["name"], t["cached"], t["served"]["status"]) for t in first["targets"]
    ]
