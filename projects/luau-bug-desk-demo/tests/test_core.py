import pytest
from fastapi.testclient import TestClient

from bugdesk.luau import blank, blocks
from bugdesk.main import app
from bugdesk.report import diagnose
from bugdesk.rules import RULES, check
from bugdesk.samples import SAMPLES

EXPECTED = [
    {"datastore-no-pcall", "no-bind-to-close", "old-wait"},
    {"no-wait-for-child"},
    {"loop-no-wait"},
    {"remote-trust"},
    {"touched-unchecked"},
    {"server-localplayer"},
    {"client-datastore", "datastore-no-pcall"},
    set(),
]


def found(script, place="server"):
    return {f["rule"] for f in check(script, place)}


@pytest.mark.parametrize("sample,rules", zip(SAMPLES, EXPECTED), ids=[s["name"] for s in SAMPLES])
def test_each_waiting_report_gets_its_faults(sample, rules):
    assert found(sample["script"], sample["place"]) == rules


@pytest.mark.parametrize("rule", [r for r in RULES if r != "no-wait-for-child"])
def test_the_suggested_server_fix_does_not_trip_its_own_rule(rule):
    assert rule not in found(RULES[rule][3].split("-- Script in ServerScriptService")[-1])


def test_guarded_and_quoted_code_is_left_alone():
    ok = """local DataStoreService = game:GetService("DataStoreService")
local ok, v = pcall(function() return store:GetAsync(1) end)
local ok2 = pcall(store.SetAsync, store, 1, 2)
-- while true do end
print("wait(1) and Players.LocalPlayer")
while true do
    local x = if ok then 1 else 2
    task.wait(x)
end
"""
    assert found(ok) == set()


def test_a_call_after_the_pcall_is_not_covered_by_it():
    script = 'game:GetService("DataStoreService")\npcall(function()\n\tstore:GetAsync(1)\nend)\nstore:SetAsync(1, 2)\n'
    assert [f["lines"] for f in check(script, "server")] == [[5]]


def test_a_pause_outside_the_loop_does_not_excuse_it():
    assert found("while true do\n\tx += 1\nend\ntask.wait(1)\n") == {"loop-no-wait"}


def test_blank_keeps_lines_and_blocks_close():
    code = blank('--[[ end\nend ]]\nif a then\n\tprint("end")\nend\n')
    assert code.count("\n") == 5
    assert [(k, e == len(code)) for k, _, e in blocks(code)] == [("if", False)]


def test_the_reply_leads_with_what_the_output_shows():
    s = SAMPLES[0]
    r = diagnose(s["said"], s["script"], s["place"], s["log"])
    assert r["findings"][0]["rule"] == "datastore-no-pcall"
    assert "lines 11, 17" in r["reply"] and r["escalation"] is None


def test_an_unmatched_report_goes_to_engineering():
    s = SAMPLES[-1]
    r = diagnose(s["said"], s["script"], s["place"], s["log"])
    assert r["findings"] == [] and s["said"] in r["escalation"]


def test_api():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert "Luau Bug Desk" in c.get("/").text
    assert c.get("/api/samples").json()["themes"][0]["reports"] > 1
    assert c.post("/api/diagnose", json={"script": "wait(1)"}).json()["findings"][0]["rule"] == "old-wait"
    assert c.post("/api/diagnose", json={"script": ""}).status_code == 422
    assert c.post("/api/diagnose", json={"script": "x", "place": "moon"}).status_code == 422
