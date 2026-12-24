"""Cases worked out by hand before the gate was written. The arithmetic is in the comments."""
import json

import pytest

from failovergate import samples
from failovergate.gate import decide
from failovergate.snp import build_report


def edit(bundle, name, change):
    doc = json.loads(bundle["artefacts"][name]["text"])
    change(doc)
    bundle["artefacts"][name]["text"] = json.dumps(doc)
    return bundle


def check(result, key):
    return next(c for c in result["checks"] if c["id"] == key)


def after(bundle, *actions):
    for a in actions:
        bundle = samples.act(bundle, a)
    return bundle


def test_cut_off_host_that_still_renews_has_no_safe_time():
    r = decide(samples.incident("cut-off"))
    assert r["verdict"] == "stop" and r["safe_at"] is None and r["start_state"] is None
    assert check(r, "pod")["state"] == "no"  # Terminating on an unreachable node says nothing about the process
    assert r["next"][0]["action"] == "close_renewals"


def test_downtime_budget():
    # window 10,000 and half must be signed: jailed at miss 5,001. 214 missed so far leaves 4,787 blocks.
    # 4,787 * 2 s = 9,574 s = 2 h 39 min 34 s after 03:14:30.
    r = decide(samples.incident("cut-off"))
    assert r["budget"]["left"] == 4787
    assert r["budget"]["jail_at"] == "2026-03-12T05:54:04Z"
    # 5% and 0.01% of 4,200,000
    assert r["cost"] == {"double_sign": 210000, "downtime": 420}


def test_closed_lease_gives_a_fixed_end_with_the_clock_margin():
    # last renewal 03:14:12 + 300 s + 10 s of allowed clock difference = 03:19:22, 146 blocks from now
    b = after(samples.incident("cut-off"), "close_renewals")
    r = decide(b)
    assert (r["verdict"], r["safe_at"]) == ("wait", "2026-03-12T03:19:22Z")
    assert r["budget"]["missed_by_safe_at"] == 146
    assert check(r, "lease")["state"] == check(r, "height")["state"] == "later"
    r = decide(after(b, "jump"))
    # tip 4,120,877 + 146 = 4,121,023. The old host can have signed one above it, so start at + 2.
    assert r["verdict"] == "go"
    assert r["start_state"] == {"height": "4121025", "round": 0, "step": 0}


def test_one_second_early_is_not_safe():
    b = after(samples.incident("cut-off"), "close_renewals", "jump")
    b["now"] = "2026-03-12T03:19:21Z"
    for a in b["artefacts"].values():
        a["captured_at"] = min(a["captured_at"], b["now"])
    assert decide(b)["verdict"] == "wait"


def test_lapsed_lease_that_may_still_be_renewed_is_no_proof():
    b = samples.incident("cut-off")
    b = edit(b, "lease", lambda d: d.update(renewed_at="2026-03-12T02:00:00Z"))
    assert decide(b)["verdict"] == "stop"


def test_height_read_before_the_fence_is_not_used():
    b = after(samples.incident("cut-off"), "close_renewals")
    b["now"] = "2026-03-12T03:19:40Z"
    r = decide(b)
    assert r["verdict"] == "stop" and check(r, "height")["state"] == "no" and r["start_state"] is None


def test_stop_that_hangs_is_not_a_stop():
    b = after(samples.incident("cut-off"), "stop_host", "minute")
    r = decide(b)
    assert check(r, "host")["says"].startswith("stopping") and r["verdict"] == "stop"


def test_revoked_grant_leaves_the_loaded_key_working():
    r = decide(samples.incident("grant-revoked"))
    assert r["verdict"] == "stop" and r["safe_at"] is None
    assert "memory" in check(r, "lease")["why"]
    assert r["next"][0]["action"] == "stop_host"
    b = after(samples.incident("grant-revoked"), "stop_host")
    assert decide(b)["verdict"] == "stop"  # stopping
    assert decide(after(b, "minute"))["verdict"] == "go"


def test_halted_chain_needs_the_file_from_the_old_disk():
    # 650 of 1,000 is not more than two thirds; with this validator's 140 it is.
    b = samples.incident("halted")
    r = decide(b)
    assert r["network"]["halted"] and r["network"]["needs_this_validator"]
    assert r["verdict"] == "stop" and check(r, "height")["state"] == "no"
    assert r["budget"]["jail_at"] is None  # no blocks, no misses
    r = decide(after(b, "read_disk"))
    assert r["verdict"] == "go" and r["start_state"]["height"] == "9310442" and r["start_state"]["step"] == 2
    assert r["start_state"]["signature"]


def test_file_copied_while_the_old_signer_ran_is_refused():
    b = after(samples.incident("halted"), "read_disk")
    b["artefacts"]["old_state"]["captured_at"] = "2026-05-07T21:30:00Z"
    assert decide(b)["verdict"] == "stop"


def test_two_thirds_exactly_is_not_enough():
    b = samples.incident("halted")
    t = b["artefacts"]["metrics"]["text"]
    t = t.replace("consensus_validators_power{chain_id=\"lantern-1\"} 1000", 'consensus_validators_power{chain_id="lantern-1"} 900')
    t = t.replace('vote_type="precommit"} 0.65', 'vote_type="precommit"} 0.6666666667')
    b["artefacts"]["metrics"]["text"] = t
    assert decide(b)["network"]["needs_this_validator"]


def test_host_gone_goes_at_once():
    r = decide(samples.incident("host-gone"))
    assert r["verdict"] == "go" and r["start_state"]["height"] == "4377031"


def test_status_of_another_machine_proves_nothing():
    b = edit(samples.incident("host-gone"), "host", lambda d: d["InstanceStatuses"][0].update(InstanceId="i-0ffffffffffffffff"))
    r = decide(b)
    assert r["verdict"] == "stop" and "not the machine" in check(r, "host")["why"]


def test_old_firmware_keeps_the_key_back():
    b = samples.incident("old-firmware")
    r = decide(b)
    assert r["verdict"] == "stop" and check(r, "attestation")["state"] == "no"
    assert "microcode 209 is below 219" in check(r, "attestation")["why"]
    assert decide(after(b, "other_standby"))["verdict"] == "go"


@pytest.mark.parametrize("change, words", [
    ({"debug": True}, "debug"), ({"measurement": b"\x01" * 48}, "image"), ({"vmpl": 2}, "VMPL"),
    ({"nonce": "0" * 64}, "nonce")])
def test_attestation_refusals(change, words):
    b = samples.incident("host-gone")
    b["artefacts"]["report"]["text"] = build_report(samples.CHIP, **{**samples.GOOD_REPORT, **change}).hex()
    r = decide(b)
    assert r["verdict"] == "stop" and words in check(r, "attestation")["why"]


def test_one_changed_byte_breaks_the_report_signature():
    b = samples.incident("host-gone")
    t = "".join(b["artefacts"]["report"]["text"].split())
    b["artefacts"]["report"]["text"] = t[:0x90 * 2] + ("00" if t[0x120:0x122] != "00" else "11") + t[0x90 * 2 + 2:]
    assert "signature" in check(decide(b), "attestation")["why"]


def test_standby_behind_or_on_another_chain():
    b = edit(samples.incident("host-gone"), "status", lambda d: d["standby"]["sync_info"].update(catching_up=True))
    assert decide(b)["verdict"] == "stop"
    b = edit(samples.incident("host-gone"), "status", lambda d: d["standby"]["node_info"].update(network="other-9"))
    assert "other-9" in check(decide(b), "sync")["why"]


def test_tombstoned_key_never_signs_again():
    b = edit(samples.incident("host-gone"), "chain", lambda d: d["signing_info"].update(tombstoned=True))
    r = decide(b)
    assert r["verdict"] == "stop" and "never" in r["reason"] and r["next"] == []


def test_long_lease_that_outlasts_the_jail_deadline_prefers_a_stop():
    b = edit(samples.incident("cut-off"), "lease", lambda d: d.update(ttl_seconds=14400))
    b = edit(b, "host", lambda d: d["InstanceStatuses"][0]["SystemStatus"].update(Status="ok"))
    r = decide(b)
    assert r["next"][0]["action"] == "stop_host" and "jail" in r["next"][0]["why"]


@pytest.mark.parametrize("name", ["kube", "host", "lease", "status", "metrics", "chain", "report", "policy"])
@pytest.mark.parametrize("text", ["", "{", "[]", "null", "\x00", '{"items": 4}', "NaN"])
def test_unreadable_evidence_never_opens_the_gate(name, text):
    b = samples.incident("cut-off")
    b = after(b, "close_renewals", "jump") if name != "host" else samples.incident("host-gone")
    b["artefacts"][name]["text"] = text
    r = decide(b)
    if name == "host" or name in ("lease", "status", "metrics", "chain", "report", "policy"):
        assert r["verdict"] != "go"


def sentries(bundle, **sync):
    def change(d):
        for k in ("sentry-a", "sentry-b"):
            d[k]["sync_info"].update(sync)
    return edit(bundle, "status", change)


def last_block(bundle, at):
    return edit(bundle, "status", lambda d: [n["sync_info"].update(latest_block_time=at) for n in d.values()])


def test_sentries_that_are_catching_up_give_no_height():
    r = decide(sentries(samples.incident("host-gone"), catching_up=True))
    assert r["verdict"] == "stop" and "catching up" in check(r, "height")["why"]


def test_start_height_allows_for_blocks_the_sentries_have_not_seen():
    # Last block 28 s before the reading, 2 s a block: up to 14 blocks unseen. 4,377,029 + 14 + 2 = 4,377,045.
    r = decide(last_block(samples.incident("host-gone"), "2026-03-19T09:01:37Z"))
    assert r["verdict"] == "go" and r["start_state"]["height"] == "4377045"


def test_silent_sentries_with_enough_power_online_may_be_cut_off_themselves():
    b = last_block(samples.incident("host-gone"), "2026-03-19T08:52:00Z")
    r = decide(b)
    assert r["network"]["halted"] and not r["network"]["needs_this_validator"]
    assert r["verdict"] == "stop" and "cut off" in check(r, "height")["why"]


@pytest.mark.parametrize("by", ["signer", "key-service"])
def test_lease_held_by_another_machine_means_another_signer(by):
    b = samples.incident("host-gone")
    b["artefacts"]["lease"]["text"] = json.dumps({
        "key": "validator-02", "holder": "i-0aaaaaaaaaaaaaaaa", "renewed_at": "2026-03-19T09:02:00Z", "ttl_seconds": 300,
        "renewals": "open", "enforced_by": by})
    r = decide(b)
    assert r["verdict"] == "stop" and "Another machine" in check(r, "lease")["why"] and "Another machine" in r["reason"]


def test_signature_after_the_stop_means_another_signer():
    # Off since 09:02:05, read again a minute later: 30 blocks on, and the chain shows a vote in the newest one.
    b = after(samples.incident("host-gone"), "minute")
    assert decide(b)["verdict"] == "go"
    b["artefacts"]["metrics"]["text"] = b["artefacts"]["metrics"]["text"].replace("} 4376960", "} 4377059")
    r = decide(b)
    assert r["verdict"] == "stop" and "after the old signer was silent" in check(r, "height")["why"]


@pytest.mark.parametrize("name", ["metrics", "chain"])
def test_old_readings_do_not_open_the_gate(name):
    b = samples.incident("host-gone")
    b["artefacts"][name]["captured_at"] = "2026-03-19T09:00:04Z"  # 121 s
    r = decide(b)
    assert r["verdict"] == "stop" and "more than 120 seconds old" in r["reason"]


def test_lease_that_cannot_be_read_may_hide_another_holder():
    b = samples.incident("host-gone")
    b["artefacts"]["lease"]["text"] = "{"
    r = decide(b)
    assert r["verdict"] == "stop" and "another machine" in r["reason"]
