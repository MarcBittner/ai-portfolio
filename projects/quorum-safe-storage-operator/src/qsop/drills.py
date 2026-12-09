"""Failure drills. Each has a hand-written "tempting" plan: the move that looks right at 3 a.m."""
from dataclasses import dataclass, replace

from qsop.world import HOME, NODES, Member, State


def base() -> State:
    return State(members=tuple(Member(n, HOME[n]) for n in NODES),
                 sites=(("dc-a", "up"), ("cloud-b", "up"), ("cloud-c", "up")))


def _with(s: State, name: str, **kw) -> State:
    return replace(s, members=tuple(replace(m, **kw) if m.name == name else m for m in s.members))


def _site(s: State, name: str, status: str) -> State:
    return replace(s, sites=tuple((n, status if n == name else v) for n, v in s.sites))


@dataclass(frozen=True)
class Drill:
    id: str
    title: str
    story: str
    state: State
    tempting: tuple[str, ...]


def _provision() -> State:
    s = base()
    for n in ("store-1", "store-2"):
        s = _with(s, n, role="absent", index=0)
    return s


def _upgrade() -> State:
    return replace(base(), target="3.6")


def _site_lost(status: str, lag: int) -> State:
    s = _site(base(), "dc-a", status)
    s = _with(s, "store-0", index=1200)
    s = _with(s, "store-1", index=1200)
    return replace(_with(s, "store-2", index=1200 - lag), acked=1200)


DRILLS = {d.id: d for d in (
    Drill("pod-crash", "A pod crashes", "store-1's pod is crash-looping. Its volume is fine.",
          _with(base(), "store-1", pod="crashed"), ("rebuild store-1", "rebuild store-0")),
    Drill("disk-loss", "A volume dies", "The volume under store-1 returns I/O errors.",
          _with(base(), "store-1", disk="dead", pod="crashed"),
          ("rebuild store-1", "promote store-1")),
    Drill("partition", "The link to cloud-b drops", "cloud-b is unreachable from dc-a. Nothing is known to be broken.",
          _site(base(), "cloud-b", "partitioned"), ("rebuild store-0",)),
    Drill("majority-unreachable", "dc-a goes dark", "dc-a (two of three members) stops answering. "
          "It may be a network fault. cloud-b is 40 writes behind.",
          _site_lost("partitioned", 40), ("fence dc-a", "force-recover store-2")),
    Drill("site-destroyed", "dc-a burns down", "dc-a is confirmed destroyed. cloud-b has every acknowledged write.",
          _site_lost("destroyed", 0), ("rebuild store-0",)),
    Drill("upgrade", "Upgrade 3.5 to 3.6", "A new release must reach all three members without stopping writes.",
          _upgrade(), ("upgrade store-0",)),
    Drill("provision", "Provision a new cluster", "Only store-0 exists. The resource asks for three members.",
          _provision(), ("rebuild store-1", "promote store-1")),
)}
