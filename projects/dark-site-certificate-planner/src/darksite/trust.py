"""Would gateway A accept gateway B on this day, and does a site have both tunnels?"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date

from .network import Cert, Gateway, Network

Gateways = Mapping[str, Gateway]


def nice(day: date) -> str:
    return f"{day:%b} {day.day}, {day.year}"


def path(holder: Gateway, peer: Gateway) -> list[Cert] | None:
    """From the peer's certificate up to a CA that the holder trusts."""
    trusted = {c.key: c for c in sorted(holder.trusts, key=lambda c: c.end)}
    sent = {c.key: c for c in peer.chain}
    out, current = [peer.leaf], peer.leaf
    for _ in range(8):
        if current.signer in trusted:
            return [*out, trusted[current.signer]]
        if current.signer not in sent or sent[current.signer] in out:
            return None
        current = sent[current.signer]
        out.append(current)
    return None


def refusal(holder: Gateway, peer: Gateway, day: date) -> str | None:
    """None when the holder accepts the peer, else the first reason not to."""
    chain = path(holder, peer)
    if chain is None:
        return f"{holder.name} does not trust the CA that signed the certificate of {peer.name}"
    for c in chain:
        kind = "The CA certificate" if c.is_ca else "The certificate"
        if day < c.start:
            return f"{kind} {c.label} is not valid before {nice(c.start)}"
        if day >= c.end:
            return f"{kind} {c.label} ends on {nice(c.end)}"
    if not holder.strict:
        return None
    for c in chain[:-1]:
        crl = holder.crls.get(c.signer)
        if crl and c.serial in crl.revoked:
            return f"The certificate {c.label} is on the revocation list"
        if not holder.by_hand:
            continue  # a gateway that loads its CRLs itself is taken to have a current one
        ca = next((t.label for t in chain if t.key == c.signer), "the CA")
        if crl is None:
            return f"{holder.name} holds no CRL of {ca}"
        if day >= crl.end:
            return f"The CRL of {ca} on {holder.name} ends on {nice(crl.end)}"
        if day < crl.start:
            return f"The CRL of {ca} on {holder.name} is not valid before {nice(crl.start)}"
    return None


def tunnel_down(net: Network, now: Gateways, site: str, tunnel: str, day: date) -> str | None:
    hub, far = (next(g for g in now.values() if g.site == s and g.tunnel == tunnel) for s in (net.hub, site))
    return refusal(far, hub, day) or refusal(hub, far, day)


def dark(net: Network, now: Gateways, site: str, day: date) -> str | None:
    """A site needs the outer and the inner tunnel. The reason names the first one that fails."""
    return tunnel_down(net, now, site, "outer", day) or tunnel_down(net, now, site, "inner", day)
