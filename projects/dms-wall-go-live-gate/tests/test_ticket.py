import json

import pytest
from firm import firm

from wallgate import ticket
from wallgate.access import View
from wallgate.bundle import dump, parse
from wallgate.repro import shrink

NESTED = {"connector": [('"expand_nested_groups": true', '"expand_nested_groups": false')],
          "library_groups": [("SCREEN,cat\n", "")]}
SKIPPED = {
    "index": [("D-1,ready,public,,g:SCREEN,,2026-03-02T00:00:00Z\n", "")],
    "sync": [("", '{"op":"list_documents","workspace":"WS-1","from":"D-1","to":"D-4","status":429,'
                  '"request_id":"r-77","note":"Matter one"}\n')]}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_smallest_case_worked_out_by_hand():
    # Needed: cat's DMS user, login and account; LATERALS and its place in SCREEN; WS-1, D-1, the wall, the index row.
    # The service user stays because connector.json must name one that exists.
    r = shrink(parse(firm(**NESTED)), "cat", "D-1")
    files = dump(r.bundle)
    counts = {n: len(t.splitlines()) - 1 for n, t in files.items() if n.endswith(".csv")}
    assert counts == {"users.csv": 2, "groups.csv": 2, "security.csv": 2, "walls.csv": 1, "directory.csv": 1,
                      "accounts.csv": 1, "index.csv": 1, "library_groups.csv": 0}
    assert View(parse(files)).compare(r.person, r.doc) == ("breach", ("nested_groups",))


def test_the_small_case_carries_no_names_from_the_firm():
    for change, person in ((NESTED, "cat"), (SKIPPED, "ann")):
        r = shrink(parse(firm(**change)), person, "D-1")
        text = json.dumps(dump(r.bundle)).lower()
        for real in ("cat", "ann", "firm one", "matter", "letter", "laterals", "deal", "ws-1", "w-1", "e3"):
            assert real not in text.replace("application", ""), real
        assert r.key[r.person] == person and r.key[r.doc] == "D-1"


def test_log_line_that_explains_the_gap_survives():
    r = shrink(parse(firm(**SKIPPED)), "ann", "D-1")
    assert [e["request_id"] for e in r.bundle.log] == ["r-77"]
    assert View(r.bundle).compare(r.person, r.doc) == ("missing", ("skipped",))


def test_login_without_a_dms_user_can_be_cut_down_too():
    b = parse(firm(directory=[("", "e9,guest@firm.example,active,yes\n")],
                   accounts=[("", "guest@firm.example,ann,active\n")]))
    r = shrink(b, "guest@firm.example", "D-2")
    assert r.person == "login-1@firm.example" and View(r.bundle).compare(r.person, r.doc)[0] == "breach"


def test_nothing_to_shrink_when_the_sides_agree():
    with pytest.raises(ValueError):
        shrink(parse(firm()), "ann", "D-1")


def test_ticket_from_rules():
    t = ticket.write(parse(firm(**NESTED)), "cat", "D-1")
    assert t["source"] == "rules" and t["verified"]
    assert "user-1 finds DOC-1" in t["body"] and "permission sync" in t["body"].lower()
    assert "Matter one" not in t["body"] and "cat" not in t["body"].split()


GOOD = "user-1 can find DOC-1 although the DMS bars it. The library opened only direct members of the group."


@pytest.mark.parametrize("text, why", [
    (GOOD, ""),
    (GOOD + " This also affects user-7.", "user-7"),
    (GOOD + " It hits 4,000 documents.", "4,000"),
    (GOOD + " It hits hundreds of documents.", "hundreds"),
    (GOOD + " It hits three people.", "three"),
    (GOOD + " It hits one person.", ""),
    ("The library shows a document to someone it should not.", "user-1"),
    (GOOD + " The issue is now fixed.", "fixed"),
    ("user-1 cannot find DOC-1 although the DMS allows it.", "wrong way round"),
    (GOOD + " Cat is affected.", "real name"),
    ("", "empty"),
])
def test_model_text_is_checked(text, why):
    t = ticket.write(parse(firm(**NESTED)), "cat", "D-1", chat=lambda *a: (text, "test model"))
    if why:
        assert t["source"] == "rules" and why in t["checked"] and text not in (t["summary"], None)
    else:
        assert t["source"] == "model" and t["summary"] == text


def test_model_down_gives_the_rule_text():
    def down(*_):
        raise OSError("refused")

    t = ticket.write(parse(firm(**NESTED)), "cat", "D-1", chat=down)
    assert t["source"] == "rules" and t["checked"] == "The model did not answer."
