"""A validating resolver: Unbound, one fresh process and an empty cache for each check."""

import shutil
import socket
import subprocess
import tempfile
import time
from dataclasses import dataclass, field

import dns.exception
import dns.flags
import dns.message
import dns.query
import dns.rcode
import dns.rdatatype

from . import names

UNBOUND = shutil.which("unbound") or "/usr/sbin/unbound"
# RFC 8914: DNSSEC indeterminate is 5; these say the answer failed validation.
BOGUS_CODES = {1, 2, 6, 7, 8, 9, 10, 11, 12}


@dataclass
class Lookup:
    name: str
    kind: str
    status: str  # secure, insecure, bogus or indeterminate (RFC 4035, 4.3)
    rcode: str
    ede: str = ""
    records: list = field(default_factory=list)
    rdatas: list = field(default_factory=list)

    def describe(self):
        head = f"{self.name} {self.kind}: {self.status} ({self.rcode}{', ' + self.ede if self.ede else ''})"
        if self.records:
            return "\n".join([head] + [f"  {r}" for r in self.records])
        if self.status in ("secure", "insecure") and self.rcode in ("NOERROR", "NXDOMAIN"):
            proof = "signed proof (NSEC) that it does not exist" if self.status == "secure" else "no record"
            return f"{head}\n  {proof}"
        return head


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Resolver:
    def __init__(self, upstream_port, anchor_ds):
        self.upstream_port, self.anchor_ds = upstream_port, anchor_ds

    def __enter__(self):
        self._dir = tempfile.TemporaryDirectory(prefix="unbound-")
        for _ in range(3):  # the free port can be taken between the probe and the start
            self.port = _free_port()
            if self._start():
                return self
        self._dir.cleanup()
        raise RuntimeError("the resolver did not start")

    def _start(self):
        config = f"""server:
  interface: 127.0.0.1
  port: {self.port}
  do-daemonize: no
  do-ip6: no
  do-tcp: no
  username: ""
  chroot: ""
  directory: "{self._dir.name}"
  pidfile: ""
  use-syslog: no
  logfile: ""
  do-not-query-localhost: no
  module-config: "validator iterator"
  trust-anchor: "{names.TOP} IN DS {self.anchor_ds.to_text()}"
  local-zone: "{names.TOP}" nodefault
  qname-minimisation: no
  trust-anchor-signaling: no
  ede: yes
  val-log-level: 2
  msg-cache-size: 64k
  rrset-cache-size: 64k
  key-cache-size: 64k
  neg-cache-size: 64k
  infra-cache-numhosts: 16
  outgoing-range: 16
  num-queries-per-thread: 8
  so-reuseport: no
stub-zone:
  name: "{names.TOP}"
  stub-addr: 127.0.0.1@{self.upstream_port}
stub-zone:
  name: "{names.ZONE}"
  stub-addr: 127.0.0.1@{self.upstream_port}
remote-control:
  control-enable: no
"""
        path = f"{self._dir.name}/unbound.conf"
        with open(path, "w") as out:
            out.write(config)
        self._process = subprocess.Popen([UNBOUND, "-d", "-c", path], stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
        ready = dns.message.make_query("1.0.0.127.in-addr.arpa.", "PTR")  # answered from its own table
        end = time.monotonic() + 2
        while time.monotonic() < end and self._process.poll() is None:
            try:
                dns.query.udp(ready, "127.0.0.1", port=self.port, timeout=0.05)
                return True
            except (dns.exception.Timeout, OSError):
                time.sleep(0.01)
        self._stop()
        return False

    def _stop(self):
        self._process.kill()
        self._process.wait(timeout=2)

    def __exit__(self, *exc):
        self._stop()
        self._dir.cleanup()

    def lookup(self, name, kind, timeout=1.5):
        query = dns.message.make_query(name, kind, want_dnssec=True)
        query.flags |= dns.flags.AD
        try:
            response = dns.query.udp(query, "127.0.0.1", port=self.port, timeout=timeout)
        except (dns.exception.Timeout, OSError):
            return Lookup(name, kind, "indeterminate", "no answer in time")
        rcode = dns.rcode.to_text(response.rcode())
        codes = [(int(o.code), o.text) for o in response.options if getattr(o, "code", None) is not None
                 and hasattr(o, "text")]
        ede = "; ".join(f"EDE {code}" + (f" {text}" if text else "") for code, text in codes)
        result = Lookup(name, kind, "indeterminate", rcode, ede)
        if response.rcode() in (dns.rcode.NOERROR, dns.rcode.NXDOMAIN):
            result.status = "secure" if response.flags & dns.flags.AD else "insecure"
            for rrset in response.answer:
                if rrset.rdtype == dns.rdatatype.from_text(kind):
                    result.rdatas = list(rrset)
                    result.records = [r.to_text() for r in rrset]
        elif any(code in BOGUS_CODES for code, _ in codes):
            result.status = "bogus"
        return result
