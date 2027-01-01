"""Sets the two agents up for one meeting: certificates, signed DNS and the supplier's server."""

import dns.name
import dns.rdata
import dns.rdataclass
import dns.rdatatype
import dns.rrset

from . import a2a_forms, names
from .checker import Buyer
from .dnsserver import DnsServer, supplier_zone
from .names import NAME
from .supplier import Supplier
from .zones import build, card_digest, tlsa_text

__all__ = ["NAME", "Stage"]

SERVED_AFTER_RENEWAL = {"new": "renewed", "done": "renewed", "forgotten": "renewed", "samekey": "samekey"}
ANNOUNCED = {None: ["genuine"], "old": ["genuine", "renewed"], "new": ["genuine", "renewed"],
             "done": ["renewed"], "samekey": ["genuine"], "forgotten": ["genuine"]}


class Stage:
    def __init__(self, world, spec, card_key_url=None):
        self.world, self.spec, self.card_key_url = world, spec, card_key_url

    def __enter__(self):
        world, spec = self.world, self.spec
        shape = {"key": spec.key, "intermediate": spec.intermediate, "wildcard": spec.wildcard}
        served = spec.served
        if spec.dns in ("changed", "stripped"):
            served = "second"  # whoever rewrites the entry does it to put their own server on the line
        if served == "genuine":
            served = SERVED_AFTER_RENEWAL.get(spec.renewal, "genuine")
        known = [names.BUYER, names.OTHER_BUYER] if spec.buyer_known else [names.OTHER_BUYER]
        self.supplier = Supplier(world, shape, served, known, may_order=known)
        original = a2a_forms.card_bytes(self.supplier.port, key_url=self.card_key_url)
        changed = a2a_forms.card_bytes(self.supplier.port, extra_skill=True, key_url=self.card_key_url)
        self.supplier.card = changed if spec.card == "changed" else original

        selector = 1 if spec.record == "key" else 0
        # A supplier whose own certificate is out of date or misnamed has announced exactly that one.
        announced = [served] if served in ("expired", "wrong_name") else ANNOUNCED[spec.renewal]
        leaves = [world.leaf(a, **shape) for a in announced]
        if world.previous and announced == ["genuine"]:  # old and new side by side after a change
            earlier = world.previous.issued("genuine", **shape)
            leaves += [earlier] if earlier else []
        records = [] if spec.tlsa == "absent" else [tlsa_text(leaf.cert, selector) for leaf in leaves]
        zones, self.anchor_ds = build(world.made, records, self.supplier.port, card_digest(original),
                                      signed=spec.signed, stale=spec.dns == "stale")
        self.dns = DnsServer(zones, self._tamper(tlsa_text(world.leaf(served, **shape).cert, selector)))
        self.buyer = Buyer(self.dns.port, self.anchor_ds, world.trust_file, world.buyer().path)
        return self

    def __exit__(self, *exc):
        self.dns.close()
        self.supplier.close()

    def _tamper(self, other_record):
        """What happens to answers on the way, if anything."""
        spec = self.spec
        owner = dns.name.from_text(f"_{self.supplier.port}._tcp.{NAME}.")

        def tamper(name, rdtype, response):
            if spec.dns == "silent" and supplier_zone(name):
                return None
            if name != owner or rdtype != dns.rdatatype.TLSA:
                return response
            if spec.tlsa == "cut":
                response.answer.clear()
                response.authority[:] = [r for r in response.authority if r.rdtype == dns.rdatatype.SOA]
            elif spec.dns in ("changed", "stripped"):
                rewritten = dns.rrset.RRset(name, dns.rdataclass.IN, dns.rdatatype.TLSA)
                rewritten.add(dns.rdata.from_text("IN", "TLSA", other_record), ttl=60)
                signatures = [r for r in response.answer if r.rdtype == dns.rdatatype.RRSIG]
                response.answer[:] = [rewritten] + (signatures if spec.dns == "changed" else [])
            return response

        return tamper
