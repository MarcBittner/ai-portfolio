import pytest

from gateway_appsec.cvss import base_score, parse, severity
from gateway_appsec.kb import KB


@pytest.mark.parametrize("vec,score", [
    ("AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", 9.8),
    ("AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H", 8.8),
    ("AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:N/A:N", 6.5),
    ("AV:N/AC:L/PR:L/UI:N/S:C/C:H/I:N/A:N", 7.7),
    ("AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H", 10.0),
    ("AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N", 0.0),
])
def test_known_scores(vec, score):
    assert base_score("CVSS:3.1/" + vec) == score


def test_bad_vectors():
    with pytest.raises(ValueError):
        parse("CVSS:3.0/AV:N")
    with pytest.raises(ValueError):
        parse("CVSS:3.1/AV:N/AC:L")


def test_severity_bands():
    assert [severity(x) for x in (0, 3.9, 4.0, 6.9, 7.0, 8.9, 9.0)] == ["none", "low", "medium", "medium", "high", "high", "critical"]


def test_every_kb_entry_scored_from_its_vector():
    for k in KB.values():
        assert k["cvss"] == base_score(k["vector"]) and k["severity"] == severity(k["cvss"])
