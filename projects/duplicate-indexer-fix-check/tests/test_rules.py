"""The hard rule: which copy is the extra one."""

import pytest
import rules

OLDER, SAME_NAME, IDLE = rules.RULES


def copy(project, started, asked, network="main", service="indexer"):
    return {"project": project, "service": service, "network": network, "started": started,
            "asked_lately": asked, "data": f"/s/volumes/{project}_data"}


def seen(*copies, data=(), folders=("chain-indexer",)):
    return {"server_dir": "/s", "copies": list(copies), "data": list(data),
            "folders": [{"folder": f, "file": f"/s/{f}/compose.yaml", "project": f, "name_line": None}
                        for f in folders]}


def stopped(rule, *copies):
    return [entry["project"] for entry in rules.extra_copies(seen(*copies), rule)]


def test_the_copy_no_app_asks_is_extra_whether_it_is_older_or_newer():
    assert stopped(IDLE, copy("indexer", 1, 0), copy("chain-indexer", 2, 5)) == ["indexer"]
    assert stopped(IDLE, copy("indexer", 1, 5), copy("chain-indexer", 2, 0)) == ["chain-indexer"]


def test_two_networks_are_two_copies_that_belong():
    assert stopped(IDLE, copy("indexer-main", 1, 5), copy("indexer-test", 2, 5, "test")) == []
    assert stopped(IDLE, copy("indexer-main", 1, 5), copy("indexer-test", 2, 0, "test")) == []


@pytest.mark.parametrize("asked", [(0, 0), (4, 4)])
def test_nothing_is_stopped_when_the_server_does_not_say_which_one(asked):
    assert stopped(IDLE, copy("indexer", 1, asked[0]), copy("chain-indexer", 2, asked[1])) == []


def test_the_age_rule_stops_the_copy_apps_use_and_says_so():
    [entry] = rules.extra_copies(seen(copy("indexer", 1, 5), copy("chain-indexer", 2, 0)), OLDER)
    assert entry["project"] == "indexer" and entry["dark"]


def test_the_name_rule_takes_the_test_network_down():
    [entry] = rules.extra_copies(
        seen(copy("indexer-main", 1, 5), copy("indexer-test", 2, 5, "test"), folders=()), SAME_NAME)
    assert entry["project"] == "indexer-test" and entry["dark"]


def test_the_plan_names_the_file_to_pin_and_the_project_to_pin_it_to():
    [entry] = rules.extra_copies(seen(copy("indexer", 1, 5), copy("chain-indexer", 2, 0)), IDLE)
    assert (entry["compose_file"], entry["keep"], entry["dark"]) == ("/s/chain-indexer/compose.yaml", "indexer", False)


def test_data_left_by_a_broken_run_is_still_compared():
    left = {"project": "indexer", "path": "/s/volumes/indexer_data", "network": "main"}
    [entry] = rules.extra_copies(seen(copy("chain-indexer", 2, 5), data=[left]), IDLE)
    assert (entry["project"], entry["running"], entry["keep"]) == ("indexer", False, "chain-indexer")


def test_data_of_another_network_is_left_alone():
    left = {"project": "indexer-test", "path": "/s/volumes/indexer-test_data", "network": "test"}
    assert rules.extra_copies(seen(copy("chain-indexer", 2, 5), data=[left]), IDLE) == []
