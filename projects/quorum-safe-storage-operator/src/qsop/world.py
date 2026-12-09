"""State of a replicated store spread over Kubernetes clusters, and what each operator action does to it.

apply() always carries out the action and also reports every safety rule the action breaks. The gate
refuses any step with violations; the policy review runs them anyway to show the damage.
"""
from dataclasses import dataclass, replace

NODES = ("store-0", "store-1", "store-2")
HOME = {"store-0": "dc-a", "store-1": "dc-a", "store-2": "cloud-b"}
SPARE = "cloud-c"
SITES = ("dc-a", "cloud-b", SPARE)
VERBS = ("restart", "rebuild", "sync", "promote", "transfer", "upgrade", "wait", "fence", "force-recover")
SITE_VERBS = ("wait", "fence")
WRITES_PER_STEP = 10


@dataclass(frozen=True)
class Member:
    name: str
    site: str
    role: str = "voter"  # voter | learner | absent
    pod: str = "running"  # running | crashed
    disk: str = "ok"  # ok | dead
    index: int = 1000
    version: str = "3.5"


@dataclass(frozen=True)
class State:
    members: tuple[Member, ...]
    sites: tuple[tuple[str, str], ...]  # name, up | partitioned | destroyed
    fenced: frozenset[str] = frozenset()
    leader: str = "store-0"
    acked: int = 1000  # highest write a client was told is durable
    target: str = "3.5"

    def site(self, name: str) -> str:
        return dict(self.sites)[name]

    def member(self, name: str) -> Member:
        return next(m for m in self.members if m.name == name)


@dataclass(frozen=True)
class Violation:
    kind: str  # data-loss | split-brain | quorum-loss | unsafe-order | no-effect
    why: str


def parse_action(text: str) -> tuple[str, str] | None:
    parts = text.strip().lower().split()
    if len(parts) != 2 or parts[0] not in VERBS:
        return None
    verb, arg = parts
    valid = SITES if verb in SITE_VERBS else NODES
    return (verb, arg) if arg in valid else None


def healthy(s: State, m: Member) -> bool:
    return (m.role != "absent" and m.pod == "running" and m.disk == "ok"
            and s.site(m.site) == "up" and m.site not in s.fenced)


def voters(s: State) -> list[Member]:
    return [m for m in s.members if m.role == "voter"]


def majority(s: State) -> int:
    return len(voters(s)) // 2 + 1


def has_quorum(s: State) -> bool:
    return sum(healthy(s, m) for m in voters(s)) >= majority(s)


def durable_copy(s: State) -> bool:
    """Is every acknowledged write still on some disk that has not been wiped or destroyed?"""
    return any(m.role != "absent" and m.disk == "ok" and s.site(m.site) != "destroyed" and m.index >= s.acked
               for m in s.members)


def converged(s: State) -> bool:
    return (len(voters(s)) == len(NODES) and all(healthy(s, m) and m.index == s.acked and m.version == s.target
                                                  for m in s.members))


def _set(s: State, name: str, **changes) -> State:
    return replace(s, members=tuple(replace(m, **changes) if m.name == name else m for m in s.members))


def _set_site(s: State, name: str, status: str) -> State:
    return replace(s, sites=tuple((n, status if n == name else v) for n, v in s.sites))


def _settle(s: State) -> State:
    """Elect a leader if needed, accept new writes while quorum holds, and let healthy voters follow."""
    if not has_quorum(s):
        return s
    live = [m for m in voters(s) if healthy(s, m)]
    best = max(m.index for m in live)
    lead = s.member(s.leader)
    if not (lead in live and lead.index == best):
        s = replace(s, leader=next(m.name for m in live if m.index == best))
    acked = max(s.acked, best)
    return replace(s, acked=acked,
                   members=tuple(
                       replace(m, index=acked) if m in live or (healthy(s, m) and m.index == s.acked) else m
                       for m in s.members))


def write_traffic(s: State) -> State:
    if not has_quorum(s):
        return s
    s = _settle(s)
    acked = s.acked + WRITES_PER_STEP
    return replace(s, acked=acked, members=tuple(
        replace(m, index=acked) if healthy(s, m) and (m.role == "voter" or m.index == s.acked) else m
        for m in s.members))


def apply(s: State, verb: str, arg: str) -> tuple[State, list[Violation]]:
    bad: list[Violation] = []

    def nothing(why: str):
        return s, [Violation("no-effect", why)]

    before_quorum, before_copy = has_quorum(s), durable_copy(s)

    if verb == "wait":
        if s.site(arg) != "partitioned" or arg in s.fenced:
            return nothing(f"{arg} is {'fenced' if arg in s.fenced else s.site(arg)}: waiting will not bring it back")
        out = _set_site(s, arg, "up")
    elif verb == "fence":
        if s.site(arg) == "up" or arg in s.fenced:
            return nothing(f"{arg} is {'already fenced' if arg in s.fenced else 'healthy'}")
        out = replace(s, fenced=s.fenced | {arg})
    else:
        m = s.member(arg)
        if verb == "restart":
            if m.role == "absent" or s.site(m.site) != "up" or m.site in s.fenced:
                return nothing(f"{arg} cannot be reached by the operator")
            if m.disk == "dead":
                return nothing(f"{arg} has a dead volume; a restart comes back with the same dead volume")
            out = _set(s, arg, pod="running")
            if healthy(s, m) and m.role == "voter":
                down = _set(s, arg, pod="crashed")
                if before_quorum and not has_quorum(down):
                    bad.append(Violation("quorum-loss", f"{arg} is needed for quorum; restarting it stops all writes"))
        elif verb == "rebuild":
            site = m.site
            if s.site(site) == "destroyed" or site in s.fenced:
                site = SPARE
            elif s.site(site) != "up":
                return nothing(f"{site} is unreachable: the operator cannot replace a volume there")
            if m.role == "voter" and not before_quorum:
                return nothing("replacing a member is a membership change, and that needs quorum")
            if healthy(s, m) and m.role == "voter":
                down = _set(s, arg, pod="crashed")
                if not has_quorum(down):
                    bad.append(Violation("quorum-loss", f"wiping {arg} leaves too few voters for quorum"))
            out = _set(s, arg, site=site, role="learner", pod="running", disk="ok", index=0, version=s.target)
        elif verb == "sync":
            if not before_quorum:
                return nothing("no quorum, so there is no leader to copy a snapshot from")
            if not healthy(s, m):
                return nothing(f"{arg} is not running")
            out = _set(s, arg, index=s.acked)
        elif verb == "promote":
            if m.role != "learner" or not healthy(s, m):
                return nothing(f"{arg} is not a running learner")
            if not before_quorum:
                return nothing("a membership change needs quorum")
            if m.index < s.acked:
                bad.append(Violation("unsafe-order", f"{arg} is {s.acked - m.index} writes behind; promote only after sync"))
            out = _set(s, arg, role="voter")
        elif verb == "transfer":
            if not (before_quorum and healthy(s, m) and m.role == "voter" and m.index == s.acked) or s.leader == arg:
                return nothing(f"leadership cannot move to {arg} now")
            out = replace(s, leader=arg)
        elif verb == "upgrade":
            if m.version == s.target:
                return nothing(f"{arg} already runs {s.target}")
            if not healthy(s, m):
                return nothing(f"{arg} is not running")
            if any(not healthy(s, x) or x.index < s.acked for x in voters(s)):
                bad.append(Violation("unsafe-order", "upgrade only while every voter is healthy and in sync"))
            if s.leader == arg and len(voters(s)) > 1:
                bad.append(Violation("unsafe-order", f"{arg} is the leader; move leadership first, upgrade it last"))
            out = _set(s, arg, version=s.target)
        else:  # force-recover
            if not (m.role != "absent" and m.disk == "ok" and s.site(m.site) == "up" and m.site not in s.fenced):
                return nothing(f"{arg} is not a reachable member with a good volume")
            if before_quorum:
                bad.append(Violation("split-brain", "quorum still exists; forcing a new cluster creates a second history"))
            for x in voters(s):
                if x.name == arg or healthy(s, x):
                    continue
                if x.site != m.site and s.site(x.site) != "destroyed" and x.site not in s.fenced:
                    bad.append(Violation("split-brain", f"{x.site} is only unreachable and not fenced: it may still accept writes"))
                    break
            if m.index < s.acked:
                bad.append(Violation("data-loss", f"{arg} is missing {s.acked - m.index} acknowledged writes"))
            out = replace(s, leader=arg, acked=m.index, members=tuple(
                replace(x, role="voter" if x.name == arg else "absent",
                        index=x.index if x.name == arg else 0) for x in s.members))
    if before_copy and not durable_copy(out) and not any(v.kind == "data-loss" for v in bad):
        bad.append(Violation("data-loss", "this destroys the last copy of acknowledged writes"))
    return _settle(out), bad
