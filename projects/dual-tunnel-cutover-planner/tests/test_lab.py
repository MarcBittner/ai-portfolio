"""The planner must agree with what two real strongSwan gateways did (lab/ipsec_lab.py)."""

import json
from pathlib import Path

import pytest

from tunnelplan.crypto import Esp, Ike, esp_size, negotiate

LAB = json.loads((Path(__file__).parent.parent / "lab" / "results.json").read_text())
SEEN = LAB["observed"]
OLD = (Ike("old", {"aes-cbc-256"}, {"sha256"}, {"sha256"}, {14}), Esp("old", "aes-cbc-256", "sha256"))
NEW = (Ike("new", {"aes-gcm-256"}, {"sha384"}, None, {20}), Esp("new", "aes-gcm-256", None))


def agree(site, hub, site_pfs=None, hub_pfs=None):
    return negotiate([s[0] for s in site], [h[0] for h in hub], [s[1] for s in site], [h[1] for h in hub],
                     site_pfs, hub_pfs)


@pytest.mark.parametrize("name,esp", [("legacy", OLD[1]), ("cnsa", NEW[1])])
def test_wire_sizes_match_the_capture(name, esp):
    for size, wire in LAB["wire_length_in_udp"][name].items():
        assert esp_size(int(size), esp, nat=True) == wire


def test_fresh_negotiation_matches():
    assert agree([OLD], [OLD]).comes_up is SEEN["legacy_pair_comes_up"] is True
    assert agree([OLD], [NEW]).comes_up is SEEN["hub_edited_after_clear_comes_up"] is False
    assert agree([OLD], [NEW, OLD]).comes_up is SEEN["bridged_hub_accepts_legacy_site"] is True
    assert agree([NEW], [NEW, OLD]).comes_up is SEEN["bridged_hub_accepts_cnsa_site"] is True


def test_a_pfs_mismatch_comes_up_and_fails_the_first_rekey():
    odd = agree([NEW], [NEW], site_pfs=20)
    assert odd.comes_up is SEEN["pfs_only_at_site_comes_up"] is True
    assert odd.survives_rekey is SEEN["pfs_only_at_site_child_rekey_works"] is False
    same = agree([NEW], [NEW], 20, 20)
    assert same.survives_rekey is SEEN["pfs_at_both_child_rekey_works"] is True


def test_an_edit_does_not_touch_the_running_tunnel():
    assert SEEN["hub_edited_old_sa_still_carries"] is True
