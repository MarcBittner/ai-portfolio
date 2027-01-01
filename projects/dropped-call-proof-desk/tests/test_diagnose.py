import json

from handmade import CARRIER_MEDIA, CLOUD, PUBLIC, SBC, T0, Pair, sip

from callproof.capture import clock_offset, read_view
from callproof.diagnose import Evidence, diagnose


def verdict(pair, leave="", **files):
    found = diagnose(Evidence(outside=None if "o" in leave else pair.outside.bytes(),
                              sbc=None if "s" in leave else pair.sbc.bytes(), **files))
    assert len(found) == 1
    return found[0]


def short(call):
    v = call["verdict"]
    return v["rule"], v["owner"], v["status"]


def test_clock_offset_is_recovered_from_packets_in_both_directions():
    pair = Pair(skew=3.42)
    pair.answer()
    pair.bye_from_carrier(20)
    # in: sbc-outside = 0.002-3.42 ; out: sbc-outside = -0.002-3.42 ; half the sum = -3.42
    offset, both = clock_offset(read_view(pair.outside.bytes()), read_view(pair.sbc.bytes()))
    assert both and abs(offset + 3.42) < 1e-4


# The answer that never gets its ACK -------------------------------------------------

RESENDS = (2.5, 3.5, 5.5, 9.5, 13.5, 17.5, 21.5, 25.5, 29.5, 33.5)


def unacked(contact, ack):
    pair = Pair()
    ok = pair.answer(contact=contact, ack=ack)
    for t in RESENDS:
        pair.went(t, ok)
    pair.bye_from_us(34)
    return pair


def test_private_contact_loses_the_ack():
    call = verdict(unacked(SBC, ""))
    assert short(call) == ("ack_private_contact", "sbc", "proven")
    assert "11 times" in " ".join(call["verdict"]["why"])
    assert call["duration"] == 32.0


def test_private_contact_without_outside_capture_is_only_likely():
    assert short(verdict(unacked(SBC, ""), leave="o")) == ("ack_private_contact", "sbc", "likely")


def test_ack_seen_outside_but_not_inside_is_the_firewall():
    assert short(verdict(unacked(PUBLIC, "o"))) == ("ack_blocked", "firewall", "proven")


def test_ack_missing_outside_with_good_contact_is_the_carrier():
    assert short(verdict(unacked(PUBLIC, ""))) == ("ack_never_sent", "carrier", "proven")


def test_ack_missing_with_one_capture_names_nobody():
    call = verdict(unacked(PUBLIC, ""), leave="o")
    assert short(call) == ("ack_missing", "unknown", "open")
    assert "outside" in " ".join(call["verdict"]["need"])


# The refresh that is refused at the edge --------------------------------------------

TIMER = ("Session-Expires: 1800;refresher=uac",)


def refused_refresh():
    pair = Pair()
    pair.answer(extra=TIMER)
    for t in (902, 902.5, 903.5, 905.5, 909.5, 917.5, 933.5):
        pair.came(t, sip("INVITE sip:x SIP/2.0", "2 INVITE", branch="z9hG4bK5"), "o", src="198.51.100.21")
    pair.bye_from_carrier(934, "o", 'SIP;cause=408;text="refresh timed out"', src="198.51.100.21")
    pair.bye_from_us(964)
    return pair


DENY = "2027-01-15T08:15:02.000Z fw1 action=deny proto=udp src=198.51.100.21:5060 dst=203.0.113.10:5060 rule=default\n"


def test_refresh_seen_outside_only_is_the_firewall():
    call = verdict(refused_refresh(), firewall=DENY)
    assert short(call) == ("request_blocked", "firewall", "proven")
    text = " ".join(call["verdict"]["why"])
    assert "7 times" in text and "198.51.100.21" in text
    assert call["proposal"] == {"fw_sip_sources": "198.51.100.21"}


def test_refresh_case_fades_as_evidence_is_taken_away():
    assert short(verdict(refused_refresh(), leave="o", firewall=DENY)) == ("refresh_missing", "firewall", "likely")
    assert short(verdict(refused_refresh(), leave="o")) == ("refresh_missing", "unknown", "open")


def test_refresh_from_outside_alone_names_nobody_without_the_log():
    assert short(verdict(refused_refresh(), leave="s")) == ("request_unanswered", "unknown", "open")
    assert short(verdict(refused_refresh(), leave="s", firewall=DENY)) == ("request_unanswered", "firewall", "likely")


def test_refresh_resend_that_gets_through_is_not_a_block():
    pair = Pair()
    pair.answer(extra=TIMER)
    again = sip("INVITE sip:x SIP/2.0", "2 INVITE", branch="z9hG4bK5")
    pair.came(902, again, "o")
    pair.came(902.5, again)
    pair.went(902.6, sip("SIP/2.0 200 OK", "2 INVITE", branch="z9hG4bK5", contact=PUBLIC))
    pair.came(902.7, sip("ACK sip:x SIP/2.0", "2 ACK", branch="z9hG4bK6"))
    pair.bye_from_carrier(1000)
    assert short(verdict(pair)) == ("caller_hung_up", "none", "clean")


# Audio --------------------------------------------------------------------------------

def test_audio_stopped_at_the_firewall():
    pair = Pair()
    pair.answer()
    pair.audio(2.1, 500, "in", "o")
    pair.audio(2.1, 500, "out")
    pair.bye_from_carrier(13)
    assert short(verdict(pair)) == ("audio_blocked", "firewall", "proven")
    assert short(verdict(pair, leave="o")) == ("audio_missing", "unknown", "open")
    log = f"2027-01-15T08:00:03.000Z fw1 action=deny src={CARRIER_MEDIA}:30000 dst={PUBLIC}:16400\n"
    assert short(verdict(pair, leave="o", firewall=log)) == ("audio_blocked", "firewall", "proven")
    other_port = log.replace("16400", "16999")
    assert short(verdict(pair, leave="o", firewall=other_port)) == ("audio_missing", "unknown", "open")


def test_private_address_in_sdp_is_the_sbc_and_silence_with_a_good_one_is_the_carrier():
    for sdp, expected in ((f"{SBC}:16400", ("audio_private_address", "sbc", "proven")),
                          (f"{PUBLIC}:16400", ("audio_never_sent", "carrier", "proven"))):
        pair = Pair()
        pair.answer(sdp=sdp)
        pair.audio(2.1, 500, "out")
        pair.bye_from_carrier(13)
        assert short(verdict(pair)) == expected


def choppy(lose_at):
    pair = Pair()
    pair.answer()
    # 40 of 1,000 packets lost = 4.0 %
    pair.audio(2.1, 1000, "in", lose=set(range(20, 820, 20)), lose_at=lose_at)
    pair.audio(2.1, 1000, "out")
    pair.bye_from_carrier(25)
    return pair


def test_loss_is_placed_by_comparing_the_two_points():
    inside = verdict(choppy("s"))
    assert short(inside) == ("loss_at_firewall", "firewall", "proven")
    assert inside["audio"]["in"]["sbc"]["loss"] == 4.0 and inside["audio"]["in"]["outside"]["loss"] == 0.0
    assert short(verdict(choppy("os"))) == ("loss_before_edge", "carrier", "proven")
    assert short(verdict(choppy("os"), leave="o")) == ("loss_unplaced", "unknown", "open")


def test_flood_drops_are_not_read_as_a_closed_port():
    log = (f"2027-01-15T08:00:03Z fw1 action=drop src={CARRIER_MEDIA}:30000 dst={PUBLIC}:16400 count=900 "
           'reason="udp-flood, limit 2800"\n')
    assert short(verdict(choppy("s"), leave="s", firewall=log))[0] != "audio_blocked"


# Who hung up ---------------------------------------------------------------------------

def test_carrier_cut_and_normal_hang_up():
    pair = Pair()
    pair.answer()
    pair.bye_from_carrier(40, reason='Q.850;cause=38;text="Network out of order"')
    assert short(verdict(pair)) == ("carrier_cut", "carrier", "proven")
    pair = Pair()
    pair.answer()
    pair.bye_from_carrier(40, reason="Q.850;cause=16")
    assert short(verdict(pair)) == ("caller_hung_up", "none", "clean")
    # From outside alone nobody can see whether the call was whole inside.
    assert short(verdict(pair, leave="s")) == ("one_side_only", "unknown", "open")


def through_connect():
    pair = Pair()
    pair.answer()
    leg = {"call_id": "b7@sbc"}
    pair.sbc.add(T0 + 0.1, SBC, 5060, CLOUD, 5060, sip("INVITE sip:y SIP/2.0", "1 INVITE", branch="z9hG4bKb1", **leg))
    pair.sbc.add(T0 + 1.9, CLOUD, 5060, SBC, 5060, sip("SIP/2.0 200 OK", "1 INVITE", branch="z9hG4bKb1", **leg))
    pair.sbc.add(T0 + 1.91, SBC, 5060, CLOUD, 5060, sip("ACK sip:y SIP/2.0", "1 ACK", branch="z9hG4bKb2", **leg))
    pair.sbc.add(T0 + 15, CLOUD, 5060, SBC, 5060, sip("BYE sip:y SIP/2.0", "2 BYE", branch="z9hG4bKb3", **leg))
    pair.bye_from_us(15.1)
    return pair


def record(reason):
    return json.dumps({"ContactId": "c-1", "DisconnectReason": reason, "InitiationTimestamp": "2027-01-15T08:00:01Z",
                       "DisconnectTimestamp": "2027-01-15T08:00:15Z",
                       "CustomerEndpoint": {"Address": "+15550100111", "Type": "TELEPHONE_NUMBER"}})


FLOW = "\n".join(json.dumps(line) for line in (
    {"ContactId": "c-1", "ContactFlowName": "Member line", "ContactFlowModuleType": "InvokeExternalResource",
     "Timestamp": "2027-01-15T08:00:14Z", "Results": "The Lambda Function Returned An Error.",
     "Parameters": {"FunctionArn": "arn:aws:lambda:us-east-1:111122223333:function:member-lookup", "TimeLimit": "8000"}},
    {"ContactId": "c-1", "ContactFlowName": "Member line", "ContactFlowModuleType": "Disconnect",
     "Timestamp": "2027-01-15T08:00:15Z"}))


def test_contact_flow_drop_is_found_behind_a_normal_bye():
    call = verdict(through_connect(), contacts=record("CONTACT_FLOW_DISCONNECT"), flow=FLOW)
    assert short(call) == ("flow_drop", "flow", "proven")
    assert "member-lookup" in " ".join(call["verdict"]["why"])


def test_connect_side_drop_by_evidence():
    pair = through_connect()
    assert short(verdict(pair)) == ("connect_side_ended", "unknown", "open")
    assert short(verdict(pair, contacts=record("CONTACT_FLOW_DISCONNECT"))) == ("flow_drop", "flow", "likely")
    assert short(verdict(pair, contacts=record("TELECOM_PROBLEM"))) == ("connect_telecom", "connect", "proven")
    assert short(verdict(pair, contacts=record("AGENT_DISCONNECT"))) == ("agent_hung_up", "none", "clean")


# Call delivery -------------------------------------------------------------------------

def test_invite_that_never_reaches_the_sbc():
    pair = Pair()
    for t in (0, 0.5, 1.5, 3.5):
        pair.came(t, sip("INVITE sip:x SIP/2.0", "1 INVITE"), "o")
    call = verdict(pair)
    assert short(call) == ("request_blocked", "firewall", "likely")


def test_refused_call_names_who_refused_and_what_the_code_means():
    pair = Pair()
    pair.came(0, sip("INVITE sip:x SIP/2.0", "1 INVITE"))
    pair.went(0.1, sip("SIP/2.0 488 Not Acceptable Here", "1 INVITE"))
    call = verdict(pair)
    assert short(call) == ("refused", "sbc", "proven")
    assert "codec" in " ".join(call["verdict"]["why"])


def test_caller_who_gives_up_while_it_rings_is_no_fault():
    pair = Pair()
    pair.came(0, sip("INVITE sip:x SIP/2.0", "1 INVITE"))
    pair.came(20, sip("CANCEL sip:x SIP/2.0", "1 CANCEL"))
    pair.went(20.1, sip("SIP/2.0 487 Request Terminated", "1 INVITE"))
    assert short(verdict(pair)) == ("caller_gave_up", "none", "clean")


def test_lost_audio_of_ours_seen_from_outside_only_is_called_ours():
    pair = Pair()
    pair.answer()
    pair.audio(3, 500, "in")
    pair.audio(3, 500, "out", lose=range(0, 500, 10))
    pair.bye_from_carrier(14)
    v = verdict(pair, leave="s")["verdict"]
    assert v["rule"] == "loss_unplaced" and v["owner"] == "unknown"
    assert "our audio" in " ".join(v["why"]) and "SBC" in v["need"][0]
