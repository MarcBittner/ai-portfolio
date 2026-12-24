"""Decides which test results still count for the candidate build."""
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Cell:
    case: str
    config: str
    state: str          # counts, stepped, again, missing or failed
    build: str          # the build the shown result comes from
    tracker: str        # what the test tracker shows: passed, failed or empty
    why: str


def reach(rel, case, config):
    """Every module the test uses on this config, with the way from the test to it."""
    controller = rel.configs[config]["controller"]
    if (case.id, controller) in rel.ways:
        return rel.ways[case.id, controller]
    ways, queue = {}, deque()
    for m in case.covers:
        ways[m] = (m,)
        queue.append(m)
    while queue:
        m = queue.popleft()
        only = rel.modules[m]["only"]
        if only and controller not in only:
            del ways[m]
            continue
        for u in rel.modules[m]["uses"]:
            if u not in ways:
                ways[u] = (*ways[m], u)
                queue.append(u)
    rel.ways[case.id, controller] = ways
    return ways


def differences(rel, build, candidate):
    """Changes in one of the two builds only. A change that was taken out again counts as well."""
    return [c for c in rel.changes if (c in rel.builds[build]) != (c in rel.builds[candidate])]


class Judge:
    def __init__(self, rel, candidate=None):
        self.rel, self.candidate = rel, candidate or rel.candidate
        self.diff = {b: differences(rel, b, self.candidate) for b in rel.builds}
        self.latest = {}
        for case, config, build, status in rel.results:
            self.latest.setdefault((case, config), []).append((build, status))
        self.proof = {}
        for i in rel.issues:
            if i["fixed_by"]:
                self.proof.setdefault((i["case"], i["config"]), []).append(i)

    def reason(self, case, config, build):
        """Why a result from this build does not count for the candidate. Empty when it does."""
        if build == self.candidate:
            return ""
        if case.every_build:
            return (f"This test checks the build itself, so a result from {build} never counts for {self.candidate}.")
        for i in self.proof.get((case.id, config), []):
            if i["fixed_by"] in self.diff[build]:
                return f"This test has to show whether {i['key']} is there, and {i['fixed_by']}, its fix, is in only one of {build} and {self.candidate}."
        ways = reach(self.rel, case, config)
        for ch in self.diff[build]:
            for m in self.rel.changes[ch]["touches"]:
                if m in ways:
                    way = ways[m]
                    here, there = (self.candidate, build) if ch in self.rel.builds[self.candidate] else (build, self.candidate)
                    through = f"This test covers {way[0]}" + "".join(f", which uses {w}" for w in way[1:])
                    return f"{here} has {ch} ({self.rel.changes[ch]['title']}) and {there} does not. {ch} touches {m}. {through}."
        return ""

    def cell(self, case, config):
        rows = self.latest.get((case.id, config), [])
        controller = self.rel.configs[config]["controller"]
        for who, old, via in self.rel.stepped:
            if who == controller and old == case.from_version:
                return Cell(case.id, config, "stepped", "", rows[-1][1] if rows else "",
                            f"No {who} goes straight from {old} to this release. It takes {via} first, so the update from {via} is the one that counts.")
        if not rows:
            return Cell(case.id, config, "missing", "", "", "Nobody has run this test on this config.")
        tracker = rows[-1][1]
        # The newest result that still counts wins, so taking a change out can bring an older pass back.
        for build, status in reversed(rows):
            if not self.reason(case, config, build):
                if status == "failed":
                    state, word = "failed", "failed"
                else:
                    state, word = "counts", "passed"
                same = "" if build == self.candidate else f" Nothing this test uses has changed since {build}."
                return Cell(case.id, config, state, build, tracker, f"It {word} on {build}{', the candidate' if not same else ''}.{same}")
        build, status = rows[-1]
        return Cell(case.id, config, "again", build, tracker, f"It {status} on {build}. " + self.reason(case, config, build))

    def cells(self):
        rel = self.rel
        return [self.cell(c, cfg) for c in rel.cases.values() for cfg in rel.configs
                if cfg in c.on and rel.configs[cfg]["controller"] not in rel.held_back]


def untested(rel, candidate=None):
    """Changes in the candidate that no test on a shipping config can notice."""
    candidate = candidate or rel.candidate
    seen = set()
    for c in rel.cases.values():
        for cfg in c.on:
            if rel.configs[cfg]["controller"] not in rel.held_back:
                seen |= set(reach(rel, c, cfg))
    return [ch for ch in rel.changes if ch in rel.builds[candidate] and not set(rel.changes[ch]["touches"]) & seen]
