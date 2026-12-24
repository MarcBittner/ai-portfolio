"""The dates of the sample are chosen by hand in tools/make_sample.py. OpenSSL is asked for a second opinion."""

import json
import shutil
import subprocess
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

import pytest

from darksite.network import InputError, NetworkIn, load
from darksite.trust import dark, refusal, tunnel_down

RAW = json.loads((Path(__file__).parent.parent / "src/darksite/sample.json").read_text())
NET = load(NetworkIn(**RAW))


def test_a_site_can_go_dark_months_before_its_certificates_end():
    assert dark(NET, NET.gateways, "RIDGE", date(2027, 2, 8)) is None
    assert dark(NET, NET.gateways, "RIDGE", date(2027, 2, 9)) == "The CRL of OUTER-CA-1 on RIDGE-OUT ends on Feb 9, 2027"
    assert NET.gateways["RIDGE-OUT"].leaf.end == date(2027, 10, 1)


def test_a_certificate_is_worth_no_more_than_its_CA():
    assert NET.gateways["FLINT-OUT"].leaf.end == date(2027, 9, 14)
    assert tunnel_down(NET, NET.gateways, "FLINT", "outer", date(2027, 4, 19)) is None
    assert "OUTER-CA-1 ends on Apr 20" in tunnel_down(NET, NET.gateways, "FLINT", "outer", date(2027, 4, 20))


def test_the_hub_refuses_a_gateway_whose_own_certificate_ended():
    assert dark(NET, NET.gateways, "CEDAR", date(2027, 3, 1)) is None
    assert "CEDAR-OUT ends on Mar 2" in dark(NET, NET.gateways, "CEDAR", date(2027, 3, 2))


@pytest.mark.skipif(not shutil.which("openssl"), reason="needs the openssl command")
def test_openssl_says_the_same_on_the_days_around_every_end(tmp_path):
    raw = {g["name"]: g for g in RAW["gateways"]}
    for name, g in raw.items():
        for part in ("certificate", "trusts", "crls"):
            (tmp_path / f"{name}.{part}").write_text(g[part])
    ends = {c.end for g in NET.gateways.values() for c in (g.leaf, *g.trusts)} | {
        c.end for g in NET.gateways.values() for c in g.crls.values()
    }
    days = sorted({e + timedelta(days=d) for e in ends for d in (-1, 0)} | {NET.today})
    asked = refused = 0
    for holder in NET.gateways.values():
        for peer in NET.gateways.values():
            # The hub talks to each site inside one tunnel. RIDGE is the one that holds its CRLs by hand.
            if holder.name == peer.name or (holder.tunnel != peer.tunnel and holder.name != "HUB-IN"):
                continue
            for day in days:
                moment = int(datetime.combine(day, time(23, 59, 59), UTC).timestamp())
                command = ["openssl", "verify", "-attime", str(moment), "-CAfile", tmp_path / f"{holder.name}.trusts"]
                if holder.by_hand:
                    command += ["-crl_check", "-CRLfile", tmp_path / f"{holder.name}.crls"]
                accepted = subprocess.run([*command, tmp_path / f"{peer.name}.certificate"], capture_output=True).returncode == 0
                assert accepted == (refusal(holder, peer, day) is None), (holder.name, peer.name, day)
                asked += 1
                refused += not accepted
    assert asked > 300 and 50 < refused < asked - 50


def broken(**change):
    raw = json.loads(json.dumps(RAW))
    raw["gateways"][0] |= change
    return NetworkIn(**raw)


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"certificate": "nonsense"}, "HUB-OUT, certificate: this is not a PEM"),
        ({"certificate": ""}, "there is no certificate"),
        ({"certificate": "-----BEGIN PRIVATE " + "KEY-----"}, "private key"),
        ({"trusts": RAW["gateways"][1]["certificate"]}, "HUB-IN is not a CA certificate"),
        ({"crls": "nonsense"}, "not a PEM CRL"),
        ({"tunnel": "inner"}, "Site HUB has 0 outer gateways"),
    ],
)
def test_input_that_cannot_be_used_is_refused_with_the_gateway(change, words):
    with pytest.raises(InputError, match=words):
        load(broken(**change))


def test_a_certificate_from_an_unknown_CA_is_not_accepted():
    # HUB-OUT shows the certificate that the inner CA signed for HUB-IN.
    net = load(broken(certificate=RAW["gateways"][1]["certificate"]))
    assert dark(net, net.gateways, "CEDAR", net.today) == "CEDAR-OUT does not trust the CA that signed the certificate of HUB-OUT"
