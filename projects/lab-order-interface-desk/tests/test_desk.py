import pytest
from fastapi.testclient import TestClient

from orderdesk import hl7
from orderdesk.app import create_app
from orderdesk.desk import Desk, Refused


def test_msh_fields_are_numbered_like_the_standard():
    msg = hl7.parse(hl7.order("X1", "SITE", "1", "P1", "C", "99", "BM"))
    assert hl7.field(msg, "MSH", 9) == "ORM"
    assert hl7.field(msg, "MSH", 10) == "X1"
    assert hl7.field(msg, "OBR", 15) == "BM"


def test_each_bad_message_is_held_for_its_own_reason():
    held = {i: m["problem"]["code"] for i, m in Desk().messages.items() if m["status"] == "held"}
    assert held == {"M1003": "unmapped_test", "M1004": "no_order_number", "M1005": "no_provider",
                    "M1006": "duplicate", "M1007": "unmapped_test", "M1008": "no_specimen"}


def test_one_mapping_replays_every_order_it_blocked():
    desk = Desk()
    desk.act("M1003", "map", "MRD-BLOOD")
    assert desk.messages["M1003"]["status"] == desk.messages["M1007"]["status"] == "delivered"


def test_result_is_relinked_to_the_original_order():
    desk = Desk()
    desk.act("M1004", "relink")
    assert hl7.field(hl7.parse(desk.messages["M1004"]["raw"]), "OBR", 2) == "HV-90012"


def test_site_errors_need_a_corrected_message():
    desk = Desk()
    with pytest.raises(Refused):
        desk.act("M1005", "corrected")
    desk.act("M1005", "ask_site")
    assert desk.items[-1]["open"]
    desk.act("M1005", "corrected")
    assert desk.messages["M1005"]["status"] == "delivered"
    assert not desk.items[-1]["open"]


def test_go_live_needs_every_check():
    desk = Desk()
    assert not desk.readiness("lakeshore")["ready"]
    desk.act("M1003", "map", "MRD-BLOOD")
    desk.sign("lakeshore", "support")
    assert desk.readiness("lakeshore")["ready"]
    assert "Lakeshore Health, go-live in 9 days: GO" in desk.report()


def test_api_refuses_a_fix_that_does_not_fit():
    client = TestClient(create_app())
    assert client.post("/api/messages/M1006", json={"action": "relink"}).status_code == 409
    assert client.post("/api/messages/M1006", json={"action": "discard"}).status_code == 200
    assert client.get("/").status_code == 200
