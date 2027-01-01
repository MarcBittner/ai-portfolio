"""A small authoritative server for the made-up zones, with signed proofs that something is not there."""

import socket
import threading

import dns.flags
import dns.message
import dns.name
import dns.rcode
import dns.rdatatype
import dns.rrset

from . import names


def _copy(name, rdataset):
    rrset = dns.rrset.RRset(name, rdataset.rdclass, rdataset.rdtype, rdataset.covers)
    rrset.update(rdataset)
    return rrset


class DnsServer:
    def __init__(self, zones, tamper=None):
        self.zones, self.tamper = zones, tamper
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("127.0.0.1", 0))
        self.socket.settimeout(0.1)
        self.port = self.socket.getsockname()[1]
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()
        self._thread.join(timeout=2)
        self.socket.close()

    def _serve(self):
        while not self._stop.is_set():
            try:
                wire, address = self.socket.recvfrom(4096)
                response = self.answer(dns.message.from_wire(wire))
                if response is not None:
                    self.socket.sendto(response.to_wire(max_size=4096), address)
            except TimeoutError:
                continue
            except (OSError, dns.exception.DNSException):
                continue

    def answer(self, query):
        name, rdtype = query.question[0].name, query.question[0].rdtype
        response = dns.message.make_response(query)
        found = [o for o in self.zones
                 if name.is_subdomain(o) and not (rdtype == dns.rdatatype.DS and name == o)]
        if not found:
            response.set_rcode(dns.rcode.REFUSED)
            return response
        origin = max(found, key=len)
        zone, signed = self.zones[origin], bool(query.ednsflags & dns.flags.DO)
        response.flags |= dns.flags.AA

        def add(section, owner, kind):
            rdataset = zone.get_rdataset(owner, kind)
            if rdataset is None:
                return False
            section.append(_copy(owner, rdataset))
            signature = zone.get_rdataset(owner, dns.rdatatype.RRSIG, kind)
            if signature is not None and signed:
                section.append(_copy(owner, signature))
            return True

        if not add(response.answer, name, rdtype):
            add(response.authority, origin, dns.rdatatype.SOA)
            owners = sorted(n for n in zone.nodes if zone.get_rdataset(n, dns.rdatatype.NSEC) is not None)
            exists = any(n.is_subdomain(name) for n in zone.nodes)
            if not exists:
                response.set_rcode(dns.rcode.NXDOMAIN)
            if signed and owners:
                proofs = {max((n for n in owners if n <= name), default=owners[-1])}
                if not exists:
                    encloser = name.parent()
                    while not any(n.is_subdomain(encloser) for n in zone.nodes):
                        encloser = encloser.parent()
                    wildcard = dns.name.Name((b"*",) + encloser.labels)
                    proofs.add(max((n for n in owners if n <= wildcard), default=owners[-1]))
                for owner in proofs:
                    add(response.authority, owner, dns.rdatatype.NSEC)
        if self.tamper:
            return self.tamper(name, rdtype, response)
        return response


def supplier_zone(name):
    return name.is_subdomain(dns.name.from_text(names.ZONE))
