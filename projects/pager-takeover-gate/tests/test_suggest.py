import json

import numpy as np
import pytest
from helpers import dataset, flat, incident, monitor_tf

from pagergate.replay import replay_service
from pagergate.suggest import suggest
from pagergate.terraform import read

DAY = 1440
NOON = 720
rng = np.random.default_rng(1)


def world():
    """Site b fails completely at noon; at night one harmless error comes among very few requests."""
    hits_a, hits_b = flat(7 * DAY, 100), flat(7 * DAY, 5)
    err_a, err_b = flat(7 * DAY, 0), flat(7 * DAY, 0)
    for d in range(7):
        hits_a[d * DAY:d * DAY + 300] = hits_b[d * DAY:d * DAY + 300] = 1
        err_a[d * DAY + 120] = 1
    err_b[NOON:NOON + 40] = 5
    tag = {"service": "api"}
    return dataset([("api.hits", tag | {"site": "a"}, hits_a, "count"), ("api.hits", tag | {"site": "b"}, hits_b, "count"),
                    ("api.errors", tag | {"site": "a"}, err_a, "count"),
                    ("api.errors", tag | {"site": "b"}, err_b, "count")], [incident(NOON, NOON + 40)])


def reply(**kw):
    good = {"title": "Saves fail at one site", "why": "One small site hides in the total.",
            "query": "sum(last_5m):sum:api.errors{service:api} by {site}.as_count() > 8", "notify_no_data": False}
    return json.dumps(good | kw)


def ask(*answers):
    answers = list(answers)
    seen = []

    def chat(messages):
        seen.append(messages)
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a, "test model"
    return chat, seen


def test_the_rule_finds_a_monitor_that_pages_in_time_without_false_pages():
    s = suggest("api", 1, read(""), world(), "INC-1", chat=None)
    assert s["source"] == "rules" and s["trial"]["status"] == "paged" and s["trial"]["false_pages"] == 0
    after = replay_service("api", 1, read(s["terraform"]), world())
    assert after["incidents"][0]["status"] == "paged"
    assert after["incidents"][0]["minutes"] == s["trial"]["minutes"] <= 10


def test_the_rule_uses_no_data_when_the_only_sign_is_silence():
    d = dataset([("lag", {"service": "api"}, flat(DAY, 5, m720_760=np.nan), "gauge")], [incident(NOON, 760)])
    s = suggest("api", 1, read(""), d, "INC-1", chat=None)
    assert "notify_no_data" in s["terraform"] and s["trial"]["status"] == "paged"


def test_the_rule_admits_when_nothing_moved():
    d = dataset([("lag", {"service": "api"}, flat(DAY, 5), "gauge")], [incident(NOON, 760)])
    s = suggest("api", 1, read(""), d, "INC-1", chat=None)
    assert s["terraform"] == "" and "no metric" in s["why"].lower()


def test_the_rule_never_groups_by_a_resident():
    # Only a line per resident would show it: the average reaches 50, and 60 is a normal value.
    def world_by(tag):
        a, b = flat(DAY, 0, m300_320=60), flat(DAY, 0, m300_320=60, m720_760=100)
        return dataset([("wait", {"service": "api", tag: "a"}, a, "gauge"),
                        ("wait", {"service": "api", tag: "b"}, b, "gauge")], [incident(NOON, 760)])
    assert "by {site}" in suggest("api", 1, read(""), world_by("site"), "INC-1", chat=None)["terraform"]
    assert suggest("api", 1, read(""), world_by("resident_id"), "INC-1", chat=None)["terraform"] == ""


def test_a_good_model_answer_is_used_after_its_replay():
    chat, _ = ask(reply())
    s = suggest("api", 1, read(""), world(), "INC-1", chat=chat)
    # 5 errors a minute: more than 8 after two minutes.
    assert s["source"] == "test model" and s["trial"]["minutes"] == 2 and s["rejected"] == []


@pytest.mark.parametrize("bad, reason", [
    (reply(query="sum(last_5m):sum:api.errors{service:api} by {site}.as_count() > 80"), "peaked"),
    (reply(query="sum(last_5m):sum:api.errors{service:api}.as_count() > 0"), "nothing wrong"),
    (reply(query="avg(last_5m):avg:made.up{service:api} > 8"), "made.up"),
    (reply(query="avg(last_5m):forecast(avg:api.errors{*}, 'linear', 1) > 8"), "forecast"),
    (reply(query="sum(last_5m):sum:api.errors{service:other}.as_count() > 8"), "no series"),
    ("Sure! Here is a monitor.", "JSON"),
    ("[]", "JSON"),
])
def test_a_bad_answer_is_sent_back_once_with_the_reason_and_then_the_rule_answers(bad, reason):
    chat, seen = ask(bad, bad)
    s = suggest("api", 1, read(""), world(), "INC-1", chat=chat)
    assert s["source"] == "rules" and s["trial"]["status"] == "paged"
    assert len(s["rejected"]) == 2 and reason in s["rejected"][0]
    assert reason in seen[1][-1]["content"]


def test_a_repaired_answer_is_used():
    chat, _ = ask(reply(query="sum(last_5m):sum:api.errors{service:api}.as_count() > 0"), reply())
    s = suggest("api", 1, read(""), world(), "INC-1", chat=chat)
    assert s["source"] == "test model" and len(s["rejected"]) == 1


def test_a_model_that_is_gone_leaves_the_rule():
    chat, _ = ask(OSError("refused"))
    s = suggest("api", 1, read(""), world(), "INC-1", chat=chat)
    assert s["source"] == "rules" and "no answer came" in s["rejected"][0]


def test_model_text_cannot_break_out_of_the_terraform_or_page_someone_else():
    chat, _ = ask(reply(title='x" }\n resource "null" "y" { ${file("/etc/passwd")} @everyone {{resident.name}}'))
    s = suggest("api", 1, read(""), world(), "INC-1", chat=chat)
    f = read(s["terraform"])
    assert len(f.monitors) == 1 and f.resources == [] and f.monitors[0].problem == ""
    assert "@everyone" not in f.monitors[0].name and "{{" not in f.monitors[0].name


def test_no_resident_reaches_the_model_through_an_old_monitor():
    d = dataset([("err", {"service": "api", "resident_id": "R-1042"}, flat(DAY, 0, m720_760=9), "count")],
                [incident(NOON, 760)])
    old = monitor_tf("sum(last_5m):sum:err{service:api} by {resident_id}.as_count() > 5", 5,
                     message="https://r.example.com @slack-x")
    chat, seen = ask(OSError("gone"))
    suggest("api", 1, read(old), d, "INC-1", chat=chat)
    assert "wakes nobody" in str(seen) and "R-1042" not in str(seen)


def test_a_suggestion_does_not_invent_a_runbook():
    s = suggest("api", 1, read(""), world(), "INC-1", chat=None)
    assert "http" not in s["terraform"]
    assert "no runbook" in {b["kind"] for b in replay_service("api", 1, read(s["terraform"]), world())["blockers"]}
