import ipaddress

import pytest
from fastapi.testclient import TestClient

from vazmig import llm
from vazmig.api import app
from vazmig.data import SAMPLE_CSV
from vazmig.model import InventoryError, parse
from vazmig.planner import build

client = TestClient(app)


def plan(**kw):
    args = {"csv_text": SAMPLE_CSV, "vnet_cidr": "10.60.0.0/20", "mbps": 1000, "wave_size": 4, "holds": []} | kw
    return build(**args)


def targets(result):
    return {m["name"]: m["target"] for m in result["machines"]}


def test_targets_follow_the_rules():
    t = targets(plan())
    assert t["scale-gw-01"] == "stay" and t["mes-01"] == "stay"
    assert t["dc-01"] == "rebuild" and t["fs-01"] == "azure-files" and t["old-ftp-01"] == "retire"
    assert t["badge-01"] == "azure-vm"


def test_hold_keeps_a_machine_and_it_is_offered_as_unread_first():
    before = {m["name"]: m for m in plan()["machines"]}
    assert before["badge-01"]["unread_note"]
    assert targets(plan(holds=["badge-01"]))["badge-01"] == "stay"


def test_chatty_machines_share_a_wave_and_every_mover_is_placed_once():
    result = plan()
    placed = [n for w in result["waves"] for n in w["machines"]]
    assert len(placed) == len(set(placed))
    assert set(placed) == {n for n, t in targets(result).items() if t in ("azure-vm", "azure-files", "rebuild")}
    wave_of = {n: w["number"] for w in result["waves"] for n in w["machines"]}
    assert wave_of["erp-app-01"] == wave_of["erp-sql-01"] == wave_of["fs-01"]


def test_stale_restore_test_and_a_left_behind_partner_hold_the_wave():
    gates = "\n".join(g for w in plan()["waves"] for g in w["gates"])
    assert "grower-sync-01: Last restore test: 150 days ago" in gates
    assert "historian-01 talks line data to mes-01, which stays on vSphere" in gates


def test_overlapping_address_space_withholds_terraform():
    result = plan(vnet_cidr="10.20.0.0/16")
    assert result["clashes"] and result["terraform"] == ""


def test_terraform_has_gateway_endpoint_and_flow_rules():
    tf = plan()["terraform"]
    assert 'type                = "ExpressRoute"' in tf and "privatelink.file.core.windows.net" in tf
    assert 'destination_port_range     = "1433"' in tf
    assert 'type                = "Vpn"' in plan(mbps=200)["terraform"]
    for block in ipaddress.ip_network("10.60.0.0/20").subnets(new_prefix=24):
        assert tf.count(f'= ["{block}"]') <= 1


def test_powershell_holds_cutover_until_gates_are_approved():
    wave = next(w for w in plan()["waves"] if w["gates"])
    assert "Cutover is held" in wave["script"] and "Start-AzMigrateServerMigration" in wave["script"]


@pytest.mark.parametrize("bad", [
    "x,y",
    SAMPLE_CSV.replace("dc-01,on", "dc 01,on"),
    SAMPLE_CSV.replace("mes-01:5000", "gone:5000"),
])
def test_bad_inventory_is_refused(bad):
    with pytest.raises(InventoryError):
        parse(bad)


def test_api_answers_422_for_bad_input():
    assert client.post("/api/plan", json={"csv": "nope"}).status_code == 422
    assert client.post("/api/plan", json={"csv": SAMPLE_CSV, "vnet": "8.8.0.0/16"}).status_code == 422
    assert client.post("/api/summary", json={"csv": SAMPLE_CSV, "wave": 99}).status_code == 422
    assert client.get("/health").json()["ok"] is True
    assert "vSphere to Azure" in client.get("/").text


def test_note_answer_must_quote_the_note():
    note = "the door readers talk to this box"
    assert llm.check_note('{"verdict":"stay","quote":"door readers","why":"w"}', note)["verdict"] == "stay"
    assert llm.check_note('{"verdict":"stay","quote":"a USB key","why":"w"}', note) is None
    assert llm.check_note("yes, keep it", note) is None


def test_summary_with_an_invented_number_or_machine_is_rejected():
    facts = "Pilot moves badge-01."
    assert llm.grounded("Pilot moves badge-01.", facts, ["badge-01", "mes-01"])
    assert not llm.grounded("Pilot moves 7 machines.", facts, ["badge-01"])
    assert not llm.grounded("Pilot also moves mes-01.", "Pilot moves badge-01 and 1.", ["badge-01", "mes-01"])


def test_without_a_model_the_note_stays_with_the_person(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/note", json={"csv": SAMPLE_CSV, "name": "badge-01"}).json()
    assert r["verdict"] == "unsure" and r["by"] == "no model"


def test_the_pilot_holds_nothing():
    pilot = plan()["waves"][1]
    assert pilot["title"] == "Pilot" and pilot["machines"] and not pilot["gates"]
