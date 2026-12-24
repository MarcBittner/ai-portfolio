import pytest

from gw import make_gateway
from signoff import engine, writer


def test_memo_rejections():
    held = engine.assess("dc")
    for bad, why in [("YES: ship it.", "open with NO"), ("NO: R1 failed at 9999 ms.", "not in the findings"),
                     ("NO: R9 failed.", "Numbers|References"), ("NO: R1 failed.", "leaves out"),
                     ("NO: R1, PCS, XFR and F1 are open. R4 failed.", "has not been run")]:
        with pytest.raises(writer.Rejected, match=why):
            writer.check_memo(bad, held, "construction")


def test_yes_memo_must_carry_the_availability_figures():
    with pytest.raises(writer.Rejected, match="availability"):
        writer.check_memo("YES: released.", engine.assess("peak"), "construction")


@pytest.mark.parametrize("reply,source", [
    ('{"text": "The operator screen shall show a lost cooling loop within 30 s.", "method": "test"}', "model"),
    ('{"text": "A lost loop shall show within 5 s.", "method": "test"}', "rules"),
    ("not json", "rules"),
])
def test_model_requirement_is_checked(monkeypatch, reply, source):
    srv = make_gateway(reply)
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = writer.requirement("The operator must see a lost cooling loop within 30 seconds.", True)
    srv.shutdown()
    assert out["accepted"] and out["source"] == source
    assert "30" in out["text"] and "shall" in out["text"]


def test_need_without_a_limit_is_not_written():
    assert not writer.requirement("The system should be very reliable.", False)["accepted"]
