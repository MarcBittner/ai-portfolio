import inspect
import re

from fastapi.testclient import TestClient

from fibercut import report
from fibercut.api import app
from fibercut.correlate import correlate
from fibercut.network import build
from fibercut.simulate import simulate

client = TestClient(app)
RFC5424 = re.compile(r"^<\d{1,3}>1 \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z \S+ netd - [A-Z_]+ \[alarm@32473 [^\]]*\] .+$")


def test_every_cut_is_named():
    score = report.score()
    assert score["wrong"] == 0
    assert score["alone"] + score["tied"] == score["cuts"] == len(build().sections)
    assert score["alone"] >= 40


def test_correlation_gets_only_lines_and_records():
    assert list(inspect.signature(correlate).parameters) == ["lines", "inv"]
    lines = simulate(build(), report.FIRST_CUT)
    assert all(RFC5424.match(x) for x in lines)
    assert not any(report.FIRST_CUT in x for x in lines)


def test_one_ticket_for_the_first_cut():
    r = client.get("/api/run").json()
    inv = build()
    assert r["ticket"]["things"] == ["cable section Kapok – Rowan"]
    assert r["ticket"]["alarms"] + sum(s["alarms"] for s in r["second"]) + len(r["unexplained"]) == r["alarms"] == len(r["lines"])
    cut = {x for x, link in inv.links.items() if report.FIRST_CUT in link.sections}
    down = [c for c in inv.circuits.values() if all(cut & set(p) for p in c.paths)]
    spare = [c for c in inv.circuits.values() if any(cut & set(p) for p in c.paths) and c not in down]
    assert (len(r["ticket"]["down"]), len(r["ticket"]["spare"])) == (len(down), len(spare))
    assert len(r["second"]) == 1
    assert len(r["unexplained"]) == 3


def test_a_cause_explains_only_what_depends_on_it():
    inv = build()
    result = correlate(simulate(inv, report.FIRST_CUT), inv)
    for cause in result["causes"][1:]:
        for alarm in cause["alarms"]:
            assert alarm.link in cause["links"] or any(cause["links"] & set(p) for p in inv.circuits[alarm.circuit].paths)


def test_a_missing_record_makes_the_answer_worse():
    inv = build()
    good = report.run(report.FIRST_CUT)
    for link in (x for x in inv.links.values() if report.FIRST_CUT in x.sections):
        bad = report.run(report.FIRST_CUT, link.id)
        assert bad["ticket"]["alarms"] < good["ticket"]["alarms"]
        assert bad["removed"]["no_longer_fit"] > 0


def test_ties_are_shown_as_ties():
    r = report.run("S41")
    assert {"cable section Spruce – Hut 2", "cable section Hut 2 – Zelkova"} <= set(r["ticket"]["things"])


def test_visitors_do_not_share_state():
    before = client.get("/api/run").json()
    client.get("/api/run", params={"cut": "S02", "drop": "L01"})
    assert client.get("/api/run").json() == before


def test_bad_input_is_refused():
    assert client.get("/api/run", params={"cut": "S99"}).status_code == 404
    assert client.get("/api/run", params={"drop": "L999"}).status_code == 404
    assert client.get("/api/run", params={"cut": "x" * 40}).status_code == 422


def test_first_screen():
    html = client.get("/").text
    count = client.get("/api/run").json()["alarms"]
    assert f"<h1>{count} network alarms. Which one cable was cut?</h1>" in html
    assert "{{" not in html
    assert client.get("/health").json() == {"ok": True}
