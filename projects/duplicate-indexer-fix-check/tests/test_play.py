"""The playbook, run by real ansible-core against real programs."""

from pathlib import Path

from conftest import programs

from dupfix import host, report, runner, service, world

SAFE = service.SAFE_RULE


def run(server_set, names=service.ORDER, rule=SAFE, **options):
    return runner.play(server_set.root, names, rule, **options)


def changed(result):
    return {name: entry["recap"]["changed"] for name, entry in report.by_host(result["events"]).items()}


def files(server_set):
    return {str(p.relative_to(server_set.root)): p.read_text()
            for p in server_set.root.glob("server-*/**/*") if p.is_file() and p.parent.name != "run"}


def test_the_try_out_changes_nothing_and_says_what_the_real_run_then_does(lab):
    server_set = lab()
    before, written = report.state_of(server_set), files(server_set)
    tried = run(server_set, check=True)
    assert tried["code"] == 0, tried["output"]
    assert report.state_of(server_set) == before and files(server_set) == written

    real = run(server_set)
    assert real["code"] == 0, real["output"]
    for name, entry in report.by_host(real["events"]).items():
        said = report.by_host(tried["events"])[name]
        for key in ("stopped", "removed", "named"):
            assert entry[key] == said[key], (name, key)
        assert [c[2] for c in entry["compared"]] == [c[2] for c in said["compared"]], name
    assert report.state_of(server_set) == report.predicted(before, tried)
    assert programs(server_set) == {
        "server-1": ["indexer"], "server-2": ["indexer"], "server-3": ["chain-indexer"],
        "server-4": ["chain-indexer"], "server-5": ["indexer-main", "indexer-test"], "server-6": ["indexer"]}


def test_records_only_the_stopped_copy_has_keep_its_folder_and_the_run_goes_on(lab):
    server_set = lab()
    result = run(server_set)
    assert result["code"] == 0, result["output"]
    entry = report.by_host(result["events"])["server-4"]
    assert entry["compared"] == [("indexer", 3000, list(range(1, 15)))]
    assert entry["removed"] == [] and entry["stopped"] == ["indexer"]
    assert Path(server_set.server("server-4"), "volumes", "indexer_data", "blocks.jsonl").exists()
    assert not Path(server_set.server("server-3"), "volumes", "indexer_data").exists()


def test_memory_and_disk_get_room(lab):
    server_set = lab()
    short = {r["server"] for r in report.rows(server_set) if r["status"] == "short"}
    assert short == {"server 3", "server 4"}
    assert run(server_set)["code"] == 0
    rows = {r["server"]: r for r in report.rows(server_set)}
    assert not any(r["memory"]["low"] for r in rows.values())
    assert [name for name, r in rows.items() if r["disk"]["low"]] == ["server 4"]
    free = rows["server 6"]["memory"]
    assert free["free"] < host.LOW * free["total"] < free["available"]


def test_a_second_run_changes_nothing(lab):
    server_set = lab()
    assert run(server_set)["code"] == 0
    state = report.state_of(server_set)
    again = run(server_set)
    assert again["code"] == 0 and set(changed(again).values()) == {0}
    assert report.state_of(server_set) == state


def test_a_run_broken_off_halfway_ends_like_a_whole_run(lab):
    whole, broken = lab(), lab()
    assert run(whole)["code"] == 0
    first = run(broken, break_after="stop")
    assert first["code"] != 0 and any(e["type"] == "broken" for e in first["events"])
    assert report.state_of(broken) != report.state_of(whole)
    second = run(broken)
    assert second["code"] == 0, second["output"]
    assert report.state_of(broken) == report.state_of(whole)


def test_one_failed_server_stops_the_play_before_the_next_group(lab):
    """The age rule, which the page refuses, run for real: server 2 fails in the group of two."""
    server_set = lab()
    result = run(server_set, rule="older")
    hosts = report.by_host(result["events"])
    assert result["code"] != 0
    assert "get no answer" in hosts["server-2"]["failed"]
    assert not hosts["server-1"]["failed"] and not hosts["server-3"]["failed"]
    assert not {"server-4", "server-5", "server-6"} & set(hosts)
    assert programs(server_set)["server-5"] == ["indexer-main", "indexer-test"]
    assert programs(server_set)["server-4"] == ["chain-indexer", "indexer"]


def test_the_right_copy_is_found_when_the_fault_is_on_other_servers(lab):
    server_set = lab({"server-1": world.OLD_FOLDER, "server-6": world.NEW_FOLDER})
    result = run(server_set)
    assert result["code"] == 0, result["output"]
    stopped = {name: entry["stopped"] for name, entry in report.by_host(result["events"]).items() if entry["stopped"]}
    assert stopped == {"server-1": ["chain-indexer"], "server-6": ["indexer"]}


def test_a_broken_off_run_lists_every_copy_it_stopped(lab):
    server_set = lab()
    service.find(server_set)
    service.try_fix(server_set, SAFE).join()
    service.fix(server_set, "first").join()
    before = programs(server_set)
    service.fix(server_set, "others", break_off=True).join()
    after = programs(server_set)
    assert after != before
    for entry in server_set.last_run["servers"]:
        name = entry["server"].replace(" ", "-")
        if after[name] != before[name]:
            assert any(line.startswith("Stopped the indexer") for line in entry["lines"]), entry
