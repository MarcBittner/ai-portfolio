import json
import struct
from dataclasses import replace

import pytest

from callproof import desk
from callproof.diagnose import diagnose
from callproof.settings import Settings, risks
from callproof.simulate import CALLS, resends

GOOD = {"sbc_contact": "public", "fw_sip_sources": "198.51.100.20, 198.51.100.21", "sbc_rtp_low": 16384,
        "udp_flood_pps": 11000, "flow_on_error": "queue"}


def owners(**change):
    return {t["id"]: t["after"]["owner"] for t in desk.review(Settings(**change))["tickets"]}


def results(**change):
    return {t["id"]: t["result"] for t in desk.review(Settings(**change))["tickets"]}


def test_resend_times_follow_the_sip_timers():
    assert resends() == [0, 0.5, 1.5, 3.5, 7.5, 15.5, 31.5]  # T1 doubling, a new INVITE
    assert resends(cap=4.0) == [0, 0.5, 1.5, 3.5, 7.5, 11.5, 15.5, 19.5, 23.5, 27.5, 31.5]  # an answer waiting for its ACK


def test_six_tickets_as_they_come_in():
    assert owners() == {"refresh": "firewall", "lakeside": "sbc", "silent": "firewall", "cut": "carrier",
                        "greeting": "flow", "choppy": "firewall"}


@pytest.mark.parametrize(("change", "fixed"), [
    ({"fw_sip_sources": "198.51.100.16/28"}, "refresh"), ({"sbc_contact": "public"}, "lakeside"),
    ({"sbc_rtp_low": 16384}, "silent"), ({"fw_rtp_low": 10000}, "silent"), ({"flow_on_error": "queue"}, "greeting"),
    ({"udp_flood_pps": 3000}, "choppy")])
def test_each_change_repairs_its_own_ticket_and_no_other(change, fixed):
    assert [k for k, v in results(**change).items() if v == "fixed"] == [fixed]


def test_the_fix_taken_from_the_evidence_repairs_the_ticket():
    for spec in CALLS:
        call = desk.open_call(spec.id, Settings(), frozenset())
        if call["verdict"]["owner"] == "carrier":
            assert call["fix_settings"] == {}
            continue
        after = desk.review(Settings(**call["fix_settings"]))
        assert {t["id"]: t["result"] for t in after["tickets"]}[spec.id] == "fixed"
        assert after["state"] == "go", (spec.id, after["stops"])


def test_all_fixes_together_leave_the_carrier_ticket():
    review = desk.review(Settings(**GOOD))
    assert review["state"] == "go" and "5 of 6" in review["headline"]
    assert {t["id"] for t in review["tickets"] if t["result"] != "fixed"} == {"cut"}


def test_a_change_that_passes_the_calls_and_fails_at_peak_is_held():
    review = desk.review(Settings(udp_flood_pps=5000))
    assert {t["id"]: t["result"] for t in review["tickets"]}["choppy"] == "fixed"
    # 220 calls x 50 = 11,000 packets a second; 5,000 get through; 55 % are lost
    assert review["state"] == "hold" and "55%" in " ".join(review["stops"])
    assert desk.review(Settings(udp_flood_pps=5000, peak_calls=100))["state"] == "go"


def test_a_change_that_breaks_a_working_line_is_held():
    review = desk.review(Settings(fw_sip_sources="198.51.100.21"))
    assert review["state"] == "hold"
    assert all(t["after"]["status"] != "clean" for t in review["tickets"])


def test_risks_by_hand():
    def one(name, **change):
        return next(r for r in risks(Settings(**change)) if r["id"] == name)
    # SBC 10000..20000 is 10,001 ports, 10000..16383 is 6,384 of them: 63.8 %
    assert "6,384 of the 10,001" in one("overlap")["text"] and "64%" in one("overlap")["text"]
    # 16384..16999 is 616 ports, 154 calls at 4 ports
    tight = one("ports", sbc_rtp_low=16384, sbc_rtp_high=16999)
    assert not tight["ok"] and "154 calls" in tight["text"]
    assert not one("strangers", fw_sip_sources="0.0.0.0/0")["ok"]
    assert one("strangers", fw_sip_sources="198.51.100.16/28")["ok"]
    assert one("flood", udp_flood_pps=11000)["ok"] and not one("flood", udp_flood_pps=10999)["ok"]


def test_verdicts_fade_when_evidence_is_left_out():
    def status(ticket, *leave):
        v = desk.open_call(ticket, Settings(), frozenset(leave))["verdict"]
        return v["owner"], v["status"]
    assert status("refresh") == ("firewall", "proven")
    assert status("refresh", "outside") == ("firewall", "likely")
    assert status("refresh", "outside", "firewall") == ("unknown", "open")
    assert status("lakeside", "outside") == ("sbc", "likely")
    assert status("choppy", "outside") == ("firewall", "likely")
    assert status("choppy", "outside", "firewall") == ("unknown", "open")
    assert status("greeting", "flow") == ("flow", "likely")
    assert status("greeting", "flow", "contacts") == ("unknown", "open")
    assert status("cut", "outside", "firewall", "contacts", "flow") == ("carrier", "proven")


def test_no_verdict_blames_a_wrong_owner_whatever_is_left_out():
    truth = owners()
    kinds = ("outside", "sbc", "firewall", "contacts", "flow")
    for spec in CALLS:
        for bits in range(32):
            leave = frozenset(k for n, k in enumerate(kinds) if bits >> n & 1)
            if {"outside", "sbc"} <= leave:
                continue
            v = desk.open_call(spec.id, Settings(), leave)["verdict"]
            assert v["owner"] in (truth[spec.id], "unknown"), (spec.id, sorted(leave), v["title"])
            assert v["status"] != "clean", (spec.id, sorted(leave))


def test_texts_hide_phone_numbers_and_carry_the_ids():
    for spec in CALLS:
        call = desk.open_call(spec.id, Settings(), frozenset())
        for text in (call["paper"]["text"], call["note"]):
            assert spec.caller not in text and spec.caller[2:] not in text
        assert call["call_id"] in call["paper"]["text"] and spec.caller[-4:] in call["paper"]["text"]
    assert desk.open_call("cut", Settings(), frozenset())["paper"]["title"] == "Ticket to the carrier"
    assert "Send the carrier" not in desk.open_call("cut", Settings(), frozenset())["paper"]["text"]


def test_many_calls_in_one_capture_stay_apart():
    first, second = desk.evidence("cut", Settings()), desk.evidence("greeting", Settings())
    both = desk.Evidence(first.outside + second.outside[24:], first.sbc + second.sbc[24:], first.firewall + second.firewall,
                         json.dumps([json.loads(first.contacts), json.loads(second.contacts)]), first.flow + second.flow)
    assert [c["verdict"]["rule"] for c in diagnose(both)] == ["carrier_cut", "flow_drop"]


def sip_only(raw):
    """What a capture with the filter 'port 5060' would hold."""
    kept, at = raw[:24], 24
    while at < len(raw):
        size = 16 + struct.unpack_from("<I", raw, at + 8)[0]
        if b"SIP/2.0" in raw[at:at + size]:
            kept += raw[at:at + size]
        at += size
    return kept


def one_side_without_audio(ticket, settings, point):
    full = desk.evidence(ticket, settings)
    cut = {point: sip_only(getattr(full, point))}
    return diagnose(replace(full, firewall="", **cut))[0]


@pytest.mark.parametrize("point", ["outside", "sbc"])
def test_a_capture_that_holds_no_audio_blames_nobody_for_silence(point):
    for ticket in ("lakeside", "silent", "greeting", "choppy"):  # healthy calls after the repairs
        v = one_side_without_audio(ticket, Settings(**GOOD), point)["verdict"]
        assert (v["owner"], v["status"]) == ("unknown", "open"), (ticket, v["title"])
        assert "holds no audio" in " ".join(v["why"]) and "RTP" in v["need"][0]
    truth = owners()
    for ticket in ("lakeside", "silent", "cut", "greeting", "choppy"):
        v = one_side_without_audio(ticket, Settings(), point)["verdict"]
        assert v["owner"] in (truth[ticket], "unknown"), (ticket, v["title"])
        assert v["status"] != "clean"


def test_audio_is_only_called_arrived_where_its_end_was_captured():
    def states(point):
        checks = one_side_without_audio("silent", Settings(**GOOD), point)["checks"]
        return [next(c for c in checks if c["ask"] == ask)["state"] for ask in ("Did the caller's audio reach us?", "Did our audio leave?")]
    assert states("sbc") == ["unknown", "ok"]
    assert states("outside") == ["ok", "unknown"]
