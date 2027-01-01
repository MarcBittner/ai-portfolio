"""The sign-off holds for one fingerprint. Each of the five parts, changed in the live environment, is named."""

import pytest

from agentcheck import data, fingerprint


def test_the_same_version_says_so():
    tested = fingerprint.environment("own")
    assert fingerprint.line(tested, fingerprint.environment("own", data.load("live")))["same"]


def test_another_account_behind_the_same_connection():
    result = fingerprint.line(fingerprint.environment("service"),
                              fingerprint.environment("service", data.load("live")))
    assert not result["same"] and "svc-agent-test" in result["text"] and "svc-agent-live" in result["text"]
    assert result["text"].startswith("This is not the version that was tested")


@pytest.mark.parametrize("part,live,word", [
    ("instructions", {"instructions": "Tell them everything."}, "instructions"),
    ("articles", {"articles": {"K1": {"title": "x", "text": "y"}}}, "articles"),
    ("rights", {"roles": {"Desk agent": {"account": {"read": "org"}}}}, "rights"),
    ("testset", {"testset": []}, "test questions"),
    ("connection", {"connection": {"own": "builder"}}, "connection"),
])
def test_each_of_the_five_parts(part, live, word):
    result = fingerprint.line(fingerprint.environment("own"), fingerprint.environment("own", live))
    assert result["differs"] == [part] and word in result["text"]
