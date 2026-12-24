"""Runs next week's events through the automations: before-save flows, rules, after-save flows, then the cloud flows."""

from .artefacts import NUMBERS, Org
from .formula import evaluate, show

ROUNDS = 8


class Refused(Exception):
    pass


def typed(org: Org, record: dict[str, str]) -> dict:
    out = {}
    for name, v in record.items():
        kind = org.fields.get(name, {}).get("type")
        if kind in NUMBERS:
            try:
                out[name] = float(v.replace(",", "").replace("$", "")) if v.strip() else None
            except ValueError:
                out[name] = None
        elif kind == "Checkbox":
            out[name] = v.strip().lower() in ("true", "1", "yes")
        else:
            out[name] = v
    return out


class Run:
    def __init__(self, org: Org, record: dict):
        self.org, self.rec = org, dict(record)
        self.emails: list[tuple[str, str]] = []
        self.tasks: list[tuple[str, str]] = []
        self.errors: list[tuple[str, str]] = []
        self.steps: list[str] = []
        self.settled, self.modified, self.touched_by = True, False, []

    def label(self, field: str) -> str:
        return self.org.fields.get(field, {}).get("label", field)

    def check(self, new: dict, old: dict) -> None:
        for name, v in new.items():
            f = self.org.fields.get(name)
            if (
                f
                and f["restricted"]
                and f["values"] is not None
                and v not in (None, "")
                and v != old.get(name)
                and v not in f["values"]
            ):
                raise Refused(f"{f['label']} has no value {show(v)}")
            if f and f["required"] and v in (None, ""):
                raise Refused(f"{f['label']} is required")
        for rule in self.org.of("rule"):
            if evaluate(rule.body["test"], new, old):
                raise Refused(rule.body["message"] or rule.name)

    def walk(self, flow, new: dict, old: dict) -> dict:
        """The field values one Salesforce flow wants to set."""
        sets, at, steps = {}, flow.body["first"], 0
        while at and at in flow.body["steps"] and steps < 50:
            step, steps = flow.body["steps"][at], steps + 1
            now, at = {**new, **sets}, step["next"]
            if step["kind"] == "decisions":
                at = next((to for test, to in step["rules"] if evaluate(test, now, old)), at)
            elif step["kind"] in ("assignments", "recordUpdates"):
                sets |= {name: evaluate(v, now, old) for name, v in step["set"]}
            elif step["kind"] == "recordCreates":
                self.tasks.append((flow.path, show(evaluate(step["subject"], now, old))))
                self.steps.append(f'{flow.name}: creates the {step["object"].lower()} "{self.tasks[-1][1]}"')
            else:
                self.emails.append((flow.path, show(evaluate(step["subject"], now, old))))
                self.steps.append(f'{flow.name}: sends the email "{self.emails[-1][1]}"')
        return sets

    def save(self, sets: dict, who: str, source: str, inner: frozenset = frozenset()) -> bool:
        old, new = self.rec, {**self.rec, **sets}
        words = ", ".join(f"{self.label(k)} to {show(v) or 'blank'}" for k, v in sets.items())
        notes = [f"{who}: sets {words}"]
        gone = [k for k in sets if k not in self.org.fields]
        starts = lambda f: (  # noqa: E731
            f.body["on_update"]
            and evaluate(f.body["when"], new, old)
            and not (f.body["only_when_met"] and evaluate(f.body["when"], old, old))
        )
        try:
            if gone:
                raise Refused(f"there is no field {gone[0]}")
            for f in self.org.of("flow"):
                if f.body["before"] and starts(f):
                    for k, v in self.walk(f, new, old).items():
                        if new.get(k) != v:
                            notes.append(f"{f.name}: sets {self.label(k)} to {show(v) or 'blank'}")
                        new[k] = v
            self.check(new, old)
        except Refused as e:
            self.steps += [*notes, f"Salesforce refuses the save: {e}"]
            self.errors.append((source, str(e)))
            return False
        self.steps += notes
        self.rec, self.modified = new, True
        for f in self.org.of("flow"):
            if not f.body["before"] and f.path not in inner and starts(f):
                sets = self.walk(f, new, old)
                if sets:
                    self.save(sets, f.name, f.path, inner | {f.path})
        return True

    def cloud(self, flow, steps: list[dict], seen: dict) -> bool:
        for s in steps:
            if s["kind"] == "if":
                if not self.cloud(flow, s["yes"] if evaluate(s["test"], seen, seen) else s["no"], seen):
                    return False
            elif s["kind"] == "email":
                self.emails.append((flow.path, show(evaluate(s["subject"], seen, seen))))
                self.steps.append(f'{flow.name}: sends the email "{self.emails[-1][1]}"')
            else:
                self.touched_by.append(flow.path)
                if not self.save({k: evaluate(v, seen, seen) for k, v in s["set"]}, flow.name, flow.path):
                    self.steps.append(f"{flow.name}: fails, and its later steps do not run")
                    return False
        return True

    def event(self, by: str, field: str, value: str) -> "Run":
        if by == "user":
            self.save(typed(self.org, {field: value}), "User", "user")
        else:
            flow = next(
                (
                    p
                    for p in self.org.of("cloud flow")
                    if p.body["on"] == "request" and p.path.rsplit("/", 1)[-1].split(".")[0] == by
                ),
                None,
            )
            if flow is None:
                self.steps.append(f"{by}: no such flow, so nothing happens")
                return self
            body = {"renewal": self.rec.get("Id", ""), "id": self.rec.get("Id", ""), field: value}
            self.cloud(flow, flow.body["steps"], body)
        rounds = 0
        while self.modified:
            self.modified, rounds = False, rounds + 1
            if rounds > ROUNDS:
                self.settled = False
                self.steps.append(f"Still going after {ROUNDS} rounds")
                break
            seen, self.touched_by = dict(self.rec), []
            for flow in self.org.of("cloud flow"):
                if flow.body["on"] == "modified" and evaluate(flow.body["when"], seen, seen):
                    self.cloud(flow, flow.body["steps"], seen)
        return self
