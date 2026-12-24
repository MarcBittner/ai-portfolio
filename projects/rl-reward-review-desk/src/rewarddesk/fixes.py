"""Proposes a change to the checks. Whoever wrote it, rules or model, it counts only if the stored runs agree."""
import json
import re
import time
from collections.abc import Callable

from .review import Evaluation, listing, scored, show, tolerated
from .spec import Check, SpecError

FACT = re.compile(r"[$€£]?\d[\d.,]*\d|[$€£]?\d|\b[A-Za-z]+-\d[\w-]*")


def lit(v) -> str:
    if v is None:
        return "NULL"
    return "'" + v.replace("'", "''") + "'" if isinstance(v, str) else str(v)


def ident(name: str) -> str:
    return name if re.fullmatch(r"[A-Za-z_]\w*", name) else '"' + name.replace('"', '""') + '"'


def match(row: dict, skip: set[str] = frozenset()) -> str:
    return " AND ".join(f"{ident(c)} IS {lit(v)}" for c, v in row.items() if c not in skip) or "1"


class Builder:
    """Writes checks from the end state of the reference solution."""

    def __init__(self, ev: Evaluation, fine: set[str]):
        self.ev, self.fine, self.ref = ev, fine, ev.ref["state"]

    def loose_cols(self, table: str) -> set[str]:
        return {p.split(".", 1)[1] for p in self.fine | self.ev.free if p.startswith(table + ".")}

    def key(self, table: str, key: tuple) -> str:
        return match(dict(zip(self.ref[table]["pk"] or ["rowid"], key)))

    def row_there(self, table: str, row: dict) -> str:
        skip = self.loose_cols(table)
        n = sum(all(r[c] == v for c, v in row.items() if c not in skip) for r in self.ref[table]["rows"].values())
        return f"(SELECT count(*) FROM {ident(table)} WHERE {match(row, skip)}) = {n}"

    def cell(self, d: dict) -> str:
        return f"(SELECT {ident(d['col'])} FROM {ident(d['table'])} WHERE {self.key(d['table'], d['key'])}) IS {lit(d['want'])}"

    def expected(self, tables: set[str]) -> str | None:
        """Everything that the reference changed in these tables, as one check."""
        parts = []
        for d in self.ev.ref["lines"]:
            if d["table"] not in tables or d["table"] == "answer":
                continue
            if d["new"]:
                parts.append(self.row_there(d["table"], d["want_row"]))
            elif d["kind"] == "deleted":
                parts.append(f"NOT EXISTS (SELECT 1 FROM {ident(d['table'])} WHERE {self.key(d['table'], d['key'])})")
            elif d["col"] not in self.loose_cols(d["table"]):
                parts.append(self.cell(d))
        return "SELECT " + " AND ".join(dict.fromkeys(parts)) if parts else None

    def refuse(self, d: dict) -> tuple[str, str, str]:
        """A check that one wrong difference cannot pass: name, kind, sql."""
        t, table = d["table"], ident(d["table"])
        if d["kind"] == "extra":
            return f"{t}_nothing_extra", "guard", f"SELECT count(*) <= {len(self.ref[t]['rows'])} FROM {table}"
        if d["new"]:
            return f"{t}_as_asked", "goal", f"SELECT {self.row_there(t, d['want_row'])}"
        if d["kind"] == "deleted" and d["want"] == "deleted":
            return (f"{t}_row_removed", "goal",
                    f"SELECT NOT EXISTS (SELECT 1 FROM {table} WHERE {self.key(t, d['key'])})")
        if d["kind"] == "value" and d["want"] != d["start"]:
            return f"{t}_{d['col']}_as_asked", "goal", f"SELECT {self.cell(d)}"
        # The guard covers every row the reference left alone, not only the row that went wrong this time.
        pk = self.ref[t]["pk"] or ["rowid"]
        changed = {x["key"] for x in self.ev.ref["lines"] if x["table"] == t and x["col"] == d["col"] and not x["new"]}
        except_for = "".join(f" AND NOT ({' AND '.join(f's.{ident(k)} IS {lit(v)}' for k, v in zip(pk, key))})"
                             for key in sorted(changed, key=str))
        join = " AND ".join(f"t.{ident(k)} IS s.{ident(k)}" for k in pk)
        if d["kind"] == "deleted":
            return (f"{t}_rows_kept", "guard", f"SELECT count(*) = 0 FROM start.{table} s "
                    f"WHERE NOT EXISTS (SELECT 1 FROM {table} t WHERE {join}){except_for}")
        col = ident(d["col"])
        return (f"{t}_{d['col']}_kept", "guard", f"SELECT count(*) = 0 FROM {table} t JOIN start.{table} s ON {join} "
                f"WHERE t.{col} IS NOT s.{col}{except_for}")


def loosen(sql: str, unstated: list[str]) -> tuple[str, str]:
    """Keep the amounts and codes of a demanded sentence, drop its wording."""
    kept = ""
    for words in unstated:
        facts = list(dict.fromkeys(FACT.findall(words)))
        kept = kept or ", ".join(facts)

        def swap(m, facts=facts):
            left = m.group(1)
            if not facts:
                return f"length(trim({left})) > 0"
            return "(" + " AND ".join(f"{left} LIKE {lit('%' + f + '%')}" for f in facts) + ")"

        sql = re.sub(r"([\w.]+(?:\([^()']*\))?)\s*(?:==?|\bIS\b|\bLIKE\b)\s*'%?" +
                     re.escape(words.replace("'", "''")) + r"%?'", swap, sql, flags=re.IGNORECASE)
    return sql, kept


def candidates(ev: Evaluation, checks: list[dict], finding: dict, before: dict, fine: set[str]):
    """Yields (what, why, new checks), the simplest first."""
    build = Builder(ev, fine)
    if finding["kind"] in ("strict", "broken", "reference"):
        if not finding["checks"]:
            return
        k = finding["checks"][0]
        facts, old = before["checks"][k], next(c for c in checks if c["id"] == k)

        def swap(sql):
            return [{**c, "sql": sql} if c["id"] == k else c for c in checks]

        yield f"Remove {k}", "The other checks already refuse every wrong run and probe.", [c for c in checks if c["id"] != k]
        sql, kept = loosen(old["sql"], facts["unstated"])
        if sql != old["sql"]:
            yield (f"Loosen {k}", f"It keeps the fact ({kept}) and drops the wording." if kept
                   else "It asks that something was written, not for exact words.", swap(sql))
        tables = set(facts["reads"]) or {t for t in ev.start if re.search(rf"\b{re.escape(t)}\b", old["sql"])}
        sql = build.expected(tables)
        if sql:
            yield f"Rewrite {k}", "It now checks the end state of the reference solution.", swap(sql)
    elif finding["kind"] == "idle":
        turned = [{**c, "kind": "guard"} if c["id"] in finding["checks"] else c for c in checks]
        yield (f"Make {', '.join(finding['checks'])} a guard",
               "A guard pays nothing. It takes the whole reward away when it is broken.", turned)
    elif finding["kind"] == "loose":
        goals = [c["weight"] for c in checks if c["kind"] == "goal"]
        weight = round(sum(goals) / len(goals), 2) or 0.01 if goals else 1.0
        case = next(c for c in ev.cases if c["id"] == finding["cases"][0])
        # A lost or altered row says more about the mistake than an extra line in a log.
        wrong = sorted((d for d in case["lines"] if not d["same"]),
                       key=lambda d: ["deleted", "value", "missing", "extra"].index(d["kind"]))
        made = list(dict.fromkeys(build.refuse(d) for d in wrong))
        # One new check is easier to review than several, so single ones are tried first.
        for group in [[m] for m in made] + ([made] if len(made) > 1 else []):
            new, taken = list(checks), {c["id"] for c in checks}
            for name, kind, sql in group:
                name = re.sub(r"[^\w.-]", "_", name)[:36]
                while name in taken:
                    name += "x"
                taken.add(name)
                new.append({"id": name, "kind": kind, "weight": weight if kind == "goal" else 1.0, "sql": sql})
            ids = ", ".join(c["id"] for c in new[len(checks):])
            yield f"Add {ids}", "It refuses the difference that nothing checked.", new


def objection(before: dict, after: dict, finding: dict) -> str | None:
    """Why the stored runs reject a change, or None."""
    was, now = ({c["id"]: c for c in r["cases"]} for r in (before, after))
    names = {i: c["label"] if c["kind"] == "run" else f'"{c["label"]}"' for i, c in now.items()}
    paid = [names[i] for i, c in now.items() if c["verdict"] == "wrong_pass" and was[i]["verdict"] != "wrong_pass"]
    if paid:
        return f"{listing(paid)} would then be paid for wrong work"
    refused = [names[i] for i, c in now.items() if c["verdict"] == "wrong_fail" and was[i]["verdict"] != "wrong_fail"]
    if refused:
        return f"{listing(refused)} would then be refused for correct work"
    opened = [names[i] for i, c in now.items() if c["verdict"] == "open" and was[i]["verdict"] != "open"]
    if opened:
        return f"{listing(opened)} would need a new ruling"
    if now["probe:idle"]["reward"] > was["probe:idle"]["reward"]:
        return "doing nothing would earn more than before"
    if any(f["kind"] == "broken" and f["id"] not in {b["id"] for b in before["findings"]} for f in after["findings"]):
        return "a check would no longer work"
    if finding["kind"] in ("strict", "broken", "reference"):
        for k in finding["checks"][:1]:
            if k in after["checks"] and (after["checks"][k]["error"] or
                                         any(not now[i]["results"][k] for i in finding["cases"] or ["probe:reference"])):
                return "the same runs would still be refused" if finding["kind"] == "strict" \
                    else "the reference solution would still fail"
    elif any(f["id"] == finding["id"] for f in after["findings"]):
        return "it does not solve the problem"
    return None


def ask_model(spec: dict, checks: list[dict], finding: dict, before: dict, chat: Callable) -> tuple[list[dict], str, str]:
    system = ("You repair the grader of a reinforcement learning task. The grader is a list of SQLite checks. Each is one "
              "SELECT that returns 1 or 0. `start.<table>` is the untouched state. A goal pays its weight, a guard pays "
              "nothing and sets the reward to 0 when it returns 0. Make the smallest change. Do not demand wording the "
              "prompt does not ask for. Reply with JSON only: {\"action\": \"replace\" or \"add\" or \"remove\", \"id\": "
              "check id, \"kind\": \"goal\" or \"guard\", \"weight\": number, \"sql\": string, \"why\": one short sentence}.")
    wrong = [c for c in before["cases"] if c["id"] in finding["cases"]][:3]
    facts = {"prompt": spec["prompt"], "schema": spec["seed"][:4000], "checks": checks, "problem": finding["detail"],
             "examples": [{"id": c["label"], "should": c["truth"], "end_state": c["lines"][:12]} for c in wrong]}
    text, label = chat(system, json.dumps(facts, default=show))
    found = re.search(r"\{.*\}", text, re.DOTALL)
    if not found:
        raise SpecError("the model did not answer with JSON")
    try:
        reply = json.loads(found.group())
        action, cid = reply["action"], reply["id"]
        why = str(reply.get("why") or "")[:200]
        if action == "remove":
            new = [c for c in checks if c["id"] != cid]
        else:
            old = next((c for c in checks if c["id"] == cid), None)
            if (action == "replace") != bool(old) or action not in ("replace", "add"):
                raise ValueError
            made = Check.model_validate({"id": cid, "kind": reply.get("kind") or (old or {}).get("kind", "goal"),
                                         "weight": reply.get("weight") or (old or {}).get("weight", 1.0),
                                         "sql": reply["sql"]}).model_dump()
            new = [made if c["id"] == cid else c for c in checks] if old else [*checks, made]
    except (ValueError, KeyError, TypeError):
        raise SpecError("the model's answer was not a usable check") from None
    if new == checks or not new or len(new) > 20:
        raise SpecError("the model changed nothing")
    return new, why or "Written by the model.", label


def suggest(spec: dict, rulings: dict, recorded: str | None, finding_id: str, chat: Callable | None = None) -> dict:
    ev = Evaluation(spec)
    checks = ev.spec["checks"]
    before = scored(ev, checks, rulings, recorded)
    finding = next((f for f in before["findings"] if f["id"] == finding_id), None)
    if not finding:
        raise SpecError("That problem is already solved. Refresh the review.")
    if not finding["fixable"]:
        raise SpecError("No change to the checks can solve this one.")
    tried, model_note = [], "No model is connected."

    def attempt(what, new):
        if not new:
            tried.append({"what": what, "because": "no check would be left"})
            return None
        after = scored(ev, new, rulings, recorded)
        because = objection(before, after, finding)
        if because:
            tried.append({"what": what, "because": because})
        return None if because else after

    def answer(what, why, new, after, source):
        was = {c["id"]: c for c in before["cases"]}
        flips = [{"label": c["label"], "before": was[c["id"]]["reward"], "after": c["reward"]}
                 for c in after["cases"] if c["reward"] != was[c["id"]]["reward"]]
        return {"what": what, "why": why, "checks": new, "source": source, "model_note": model_note, "tried": tried,
                "flips": flips, "edits": edits(checks, new)}

    if chat:
        asked = time.monotonic()
        try:
            new, why, label = ask_model(ev.spec, checks, finding, before, chat)
            # A slow model must not eat the time that the replay is allowed.
            ev.budget.until += time.monotonic() - asked
            after = attempt("The model's change", new)
            if after:
                model_note = "The model wrote this change. The stored runs and probes accept it."
                return answer("Change the checks", why, new, after, label)
            model_note = f"The model's change was refused: {tried[-1]['because']}."
        except SpecError as e:
            model_note = f"The model was not used: {e}."
            ev.budget.until += time.monotonic() - asked
    for what, why, new in candidates(ev, checks, finding, before, tolerated(ev.cases, rulings)):
        after = attempt(what, new)
        if after:
            return answer(what, why, new, after, "Written by rules")
    return {"what": None, "why": "No automatic change survives the stored runs. Edit the check by hand.", "checks": None,
            "source": "Written by rules", "model_note": model_note, "tried": tried, "flips": [], "edits": []}


def edits(old: list[dict], new: list[dict]) -> list[dict]:
    a, b = {c["id"]: c for c in old}, {c["id"]: c for c in new}
    return [{"id": k, "before": a.get(k), "after": b.get(k)} for k in dict.fromkeys([*a, *b]) if a.get(k) != b.get(k)]
