"""One bounty report, the rule drawn from its fix, and what the rule is worth against real attacks."""
import difflib
from threading import RLock

from . import ai, attack, catalog
from .rule import BY_ID, CHANGES, FULL, draft_from_fix
from .scanner import needed, scan, use_user_identity

# Known leaks keep their original source here for good, so a fix never removes the rule's test case.
CASES = {name: src for name, src in catalog.TOOLS.items() if attack.run(src).leaks}


class Refused(Exception):
    pass


def false_alarms(rule: frozenset) -> set[str]:
    return {n for n, src in catalog.TOOLS.items() if n not in CASES and scan(src, rule)}


def missed_by(rule: frozenset) -> list[str]:
    return [n for n, src in CASES.items() if not scan(src, rule)]


def knows_report(rule: frozenset) -> bool:
    return bool(scan(catalog.REPORTED_BEFORE, rule)) and not scan(catalog.REPORTED_AFTER, rule)


def explain(ids: frozenset) -> list[dict]:
    return [{"id": c.id, "label": c.label, "why": c.why} for c in CHANGES if c.id in ids]


def objection(rule: frozenset, proposal: list[dict], searched: frozenset) -> str:
    """Why a proposed set of changes may not be used; empty when it may."""
    ids = {p["id"] for p in proposal}
    if ids - set(BY_ID):
        return f"it asked for an unknown change, {min(ids - set(BY_ID))}"
    if missed := missed_by(rule | ids):
        return f"its rule still missed {', '.join(missed)}"
    if extra := false_alarms(rule | ids) - false_alarms(rule | searched):
        return f"its rule also flagged the harmless tool {', '.join(sorted(extra))}"
    if not knows_report(rule | ids):
        return "its rule no longer tells the reported bug from its fix"
    return ""


class Desk:
    def __init__(self):
        self.lock = RLock()
        self.reset()

    @staticmethod
    def full_from_search() -> frozenset:
        draft = draft_from_fix(catalog.REPORTED_BEFORE, catalog.REPORTED_AFTER)
        return draft | needed(draft, list(CASES.values()), FULL)

    def reset(self) -> None:
        with self.lock:
            self.tools = dict(catalog.TOOLS)
            self.pulls = {n: dict(p) for n, p in catalog.PULLS.items()}
            self.changes = draft_from_fix(catalog.REPORTED_BEFORE, catalog.REPORTED_AFTER)
            self.gate = False
            self.fixed: set[str] = set()
            self.widened: dict | None = None

    def set_rule(self, changes: frozenset) -> None:
        with self.lock:
            lost = missed_by(changes)
            if self.gate and (lost or not knows_report(changes)):
                raise Refused(f"The merge check is on. This edit would make the rule miss {', '.join(lost) or 'the reported bug'}.")
            self.changes, self.widened = changes, None

    def widen(self, chat=None) -> None:
        before = self.changes
        missed = missed_by(before)
        if not missed and knows_report(before):
            return
        searched = needed(before, [catalog.REPORTED_BEFORE, *CASES.values()], FULL)
        proposal, note = ai.propose(before, {n: CASES[n] for n in missed}, chat)
        if proposal and (bad := objection(before, proposal, searched)):
            proposal, note = [], f"The model's proposal was refused: {bad}."
        with self.lock:
            if self.changes != before:
                raise Refused("Someone changed the rule meanwhile. Press Widen the rule again.")
            if proposal:
                self.changes = before | {p["id"] for p in proposal}
                rows = [{**p, "label": BY_ID[p["id"]].label} for p in proposal if p["id"] not in before]
                self.widened = {"source": "model", "changes": rows,
                                "note": "A model proposed these changes. The rule was run on the known leaks before use. The reasons are the model's own words."}
            else:
                self.changes = before | searched
                self.widened = {"source": "rules", "changes": explain(searched),
                                "note": f"{note} These changes come from a plain search. Leave one out and a known leak is missed."}

    def _safe(self, name: str, source: str) -> str:
        findings = scan(source, self.changes)
        if not findings:
            raise Refused(f"{name} is not flagged by the rule, so there is no line to fix.")
        fixed = use_user_identity(source, findings)
        after = attack.run(fixed)
        if after.leaks:
            raise Refused(f"{name} still leaks after the fix, so the fix was not kept.")
        if not after.owner_works:
            raise Refused(f"The fix stops the owner from using {name}, so it was not kept.")
        return fixed

    def fix(self, name: str) -> None:
        with self.lock:
            self.tools[name] = self._safe(name, self.tools[name])
            self.fixed.add(name)

    def fix_caught(self) -> list[str]:
        with self.lock:
            names = [n for n, src in self.tools.items() if attack.run(src).leaks and scan(src, self.changes)]
            for name in names:
                self.fix(name)
            return names

    def set_gate(self, on: bool) -> None:
        with self.lock:
            lost = missed_by(self.changes)
            if on and lost:
                raise Refused(f"Not turned on: the rule misses {len(lost)} known {'leak' if len(lost) == 1 else 'leaks'} ({', '.join(lost)}). "
                              "A check like this would pass the same bug.")
            if on and not knows_report(self.changes):
                raise Refused("Not turned on: the rule does not catch the reported bug.")
            self.gate = on

    def push_safe_read(self, number: int) -> None:
        with self.lock:
            pull = self.pulls[number]
            pull["source"] = self._safe(pull["tool"], pull["source"])

    def _case(self, source: str, shipped: str) -> dict:
        """A tool as it is now, next to the source it started with."""
        rows = zip(source.splitlines(), shipped.splitlines(), strict=True)
        return {"source": source, "attack": vars(attack.run(source)),
                "changed": [n for n, (now, before) in enumerate(rows, 1) if now != before],
                "findings": [{"line": f.line, "read": f.read, "arguments": f.arguments, "via": f.via}
                             for f in scan(source, self.changes)]}

    def _tool(self, name: str) -> dict:
        case = self._case(self.tools[name], catalog.TOOLS[name])
        flagged, leaks = bool(case["findings"]), case["attack"]["leaks"]
        verdict = {(True, True): "caught", (False, True): "missed", (True, False): "check by hand"}.get(
            (flagged, leaks), "fixed" if name in self.fixed or name == catalog.REPORTED else "clean")
        needs = needed(self.changes, [self.tools[name]], FULL) if verdict == "missed" else frozenset()
        return {"name": name, "product": catalog.PRODUCTS[name], "verdict": verdict, "needs": explain(needs),
                "note": catalog.HARMLESS.get(name, "") if verdict == "check by hand" else "", **case}

    def _pull(self, number: int, pull: dict) -> dict:
        case = self._case(pull["source"], catalog.PULLS[number]["source"])
        verdict = "not checked" if not self.gate else "blocked" if case["findings"] else "can merge"
        return {"number": number, "tool": pull["tool"], "title": pull["title"], "verdict": verdict, **case}

    def view(self) -> dict:
        with self.lock:
            before, after = catalog.REPORTED_BEFORE, catalog.REPORTED_AFTER
            diff = [row for row in difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=0)
                    if row[:1] in "+-" and row[:3] not in ("+++", "---")]
            return {
                "report": {"tool": catalog.REPORTED, "diff": diff, "attack": vars(attack.run(before))},
                "score": {"known": len(CASES), "caught": len(CASES) - len(missed_by(self.changes)),
                          "open": sum(attack.run(s).leaks for s in self.tools.values())},
                "rule": {"on": sorted(self.changes), "knows_report": knows_report(self.changes),
                         "changes": [vars(c) for c in CHANGES]},
                "widened": self.widened, "gate": self.gate,
                "tools": [self._tool(n) for n in self.tools],
                "pulls": [self._pull(n, p) for n, p in self.pulls.items()]}
