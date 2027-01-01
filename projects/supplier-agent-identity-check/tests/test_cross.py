"""A second opinion, so that our own code does not mark its own work."""
import subprocess

import dns.dnssec
import dns.message
import dns.name
import dns.query
import dns.rdatatype
import pytest

from agentcheck.resolver import Resolver
from agentcheck.spec import Spec
from agentcheck.stage import NAME, Stage

CERTS = [("genuine", True), ("second", True), ("expired", False), ("unknown_ca", False), ("wrong_name", False),
         ("renewed", True), ("samekey", True)]


@pytest.mark.parametrize("served,good", CERTS)
@pytest.mark.parametrize("key,intermediate,wildcard", [("ec", False, False), ("rsa", True, False), ("ec", True, True)])
def test_openssl_verify_agrees_on_every_certificate_set(world, served, good, key, intermediate, wildcard, tmp_path):
    with Stage(world, Spec(served=served, key=key, intermediate=intermediate, wildcard=wildcard)) as stage:
        leaf = stage.supplier.leaf
        (tmp_path / "leaf.pem").write_text(leaf.cert_pem)
        command = ["openssl", "verify", "-CAfile", stage.buyer.trust_file, "-no-CApath", "-verify_hostname", NAME]
        if leaf.chain_pem:
            (tmp_path / "chain.pem").write_text(leaf.chain_pem)
            command += ["-untrusted", str(tmp_path / "chain.pem")]
        done = subprocess.run(command + [str(tmp_path / "leaf.pem")], capture_output=True, timeout=20, check=False)
        assert (done.returncode == 0) == good, done.stderr


def validate_with_dnspython(stage, name, kind):
    """Walk from the trust anchor down with dnspython: secure, bogus or insecure."""
    def ask(qname, qtype):
        query = dns.message.make_query(qname, qtype, want_dnssec=True)
        return dns.query.udp(query, "127.0.0.1", port=stage.dns.port, timeout=2)

    def signed(answer, qname, qtype, keys):
        rrset = answer.get_rrset(answer.answer, qname, 1, qtype)
        sig = answer.get_rrset(answer.answer, qname, 1, dns.rdatatype.RRSIG, qtype)
        if rrset is None or sig is None:
            raise dns.dnssec.ValidationFailure("no signature")
        dns.dnssec.validate(rrset, sig, keys)
        return rrset

    def zone_keys(zone, ds_set):
        answer = ask(zone, dns.rdatatype.DNSKEY)
        rrset = answer.get_rrset(answer.answer, zone, 1, dns.rdatatype.DNSKEY)
        trusted = [k for k in rrset for ds in ds_set if dns.dnssec.make_ds(zone, k, ds.digest_type) == ds]
        if not trusted:
            raise dns.dnssec.ValidationFailure("no key matches the DS record")
        signed(answer, zone, dns.rdatatype.DNSKEY, {zone: rrset})
        return {zone: rrset}

    top = dns.name.from_text("example.")
    child = dns.name.from_text("millbrook.example.")
    top_keys = zone_keys(top, [stage.anchor_ds])
    answer = ask(child, dns.rdatatype.DS)
    if answer.get_rrset(answer.answer, child, 1, dns.rdatatype.DS) is None:
        return "insecure"
    try:
        child_keys = zone_keys(child, signed(answer, child, dns.rdatatype.DS, top_keys))
        qname = dns.name.from_text(name)
        signed(ask(qname, kind), qname, dns.rdatatype.from_text(kind), child_keys)
    except dns.dnssec.ValidationFailure:
        return "bogus"
    return "secure"


@pytest.mark.parametrize("spec,expected", [
    (Spec(), "secure"), (Spec(dns="changed"), "bogus"), (Spec(dns="stripped"), "bogus"),
    (Spec(dns="stale"), "bogus"), (Spec(signed=False), "insecure"),
])
def test_dnspython_and_unbound_agree(world, spec, expected):
    with Stage(world, spec) as stage, Resolver(stage.dns.port, stage.anchor_ds) as resolver:
        name = f"_{stage.supplier.port}._tcp.{NAME}."
        assert resolver.lookup(name, "TLSA").status == expected
        assert validate_with_dnspython(stage, name, "TLSA") == expected
