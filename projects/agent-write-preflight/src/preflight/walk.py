"""Follows one write from rule to rule and lists everything it sets off.

Without a reader the walk speaks about any record ("each record where ..."). With a reader it asks the instance which
records are meant, by read calls only, and names them. A step is certain only when every condition above it is.
"""
from collections import deque
from dataclasses import dataclass, field
from typing import Protocol

from .conditions import ANY, DEPENDS, MAYBE_TREE, NO, TRUE, YES, Row, atoms, evaluate, parse, text
from .rules import BusinessRule, RuleBook
from .script import Rec, Step, Text

MAX_EVENTS = 400
MAX_PER_RECORD = 6
MAX_ROWS = 500


class TooMany(Exception):
    pass


class Reader(Protocol):
    def query(self, table: str, query: str, limit: int) -> list[dict]:
        """Records that match an encoded query. Raises TooMany above the limit."""

    def get(self, table: str, sys_id: str) -> dict | None: ...


@dataclass
class Effect:
    kind: str  # insert, update, delete, field, email, rest, abort, loop
    table: str = ""
    sys_id: str | None = None
    label: str = ""
    certain: bool = True
    each: bool = False
    rule: str = ""
    script: str = ""
    line: int | None = None
    code: str = ""
    name: str = ""
    where: str = ""
    sets: dict = field(default_factory=dict)
    people: list[str] | None = None
    to: str = ""
    message: str = ""
    chain: tuple = ()
    policy: bool = False  # stopped by a data policy
    empty: list = field(default_factory=list)  # the empty fields that make a rule stop the write

    def key(self) -> tuple:
        if self.kind == "rest":
            return ("rest", self.rule)
        return (self.kind, self.name if self.kind in ("email", "abort", "field") else self.table, self.sys_id,
                self.rule if self.kind == "loop" else "")


@dataclass
class Unread:
    what: str
    why: str
    rule: str = ""
    script: str = ""
    line: int | None = None
    code: str = ""
    blocking: bool = True


@dataclass
class Found:
    rows: list  # [(Row, certain)]
    table: str


class Walk:
    def __init__(self, book: RuleBook, reader: Reader | None = None, user: str | None = None):
        self.book, self.reader, self.user = book, reader, user
        self.effects: dict[tuple, Effect] = {}
        self.unread: dict[tuple, Unread] = {}
        self.changed: dict[tuple[str, str], Row | None] = {}  # what this write has done so far
        self.added: list[tuple[str, Row, bool]] = []
        self.touched: set[str] = set()
        self.later: deque = deque()
        self.seen: set = set()
        self.visits: dict = {}
        self.events = 0
        self.reads = 0

    # --- results
    def add(self, effect: Effect) -> None:
        old = self.effects.get(k := (*effect.key(), None if effect.sys_id else effect.rule + effect.where))
        if old is None:
            self.effects[k] = effect
        else:
            old.certain = old.certain or effect.certain
            old.people = None if old.people is None or effect.people is None else \
                sorted(set(old.people) | set(effect.people))
            for name, values in effect.sets.items():
                old.sets.setdefault(name, values)

    def cannot_read(self, item: Unread) -> None:
        self.unread.setdefault((item.what, item.why, item.rule, item.script, item.line), item)

    # --- one write
    def write(self, table: str, op: str, cur: Row, prev: Row | None, certain: bool, chain: tuple = (),
              origin: Effect | None = None, quiet: bool = False) -> bool:
        """Runs the rules of a write. Returns False when it is sure that the write does not happen."""
        self.events += 1
        sys_id = cur.one("sys_id")
        place = (table, op, sys_id)
        self.visits[place] = self.visits.get(place, 0) + 1
        if self.reader is None:
            state = (*place, cur.key(), quiet)
            if state in self.seen:
                return True
            self.seen.add(state)
        if self.visits[place] > MAX_PER_RECORD:
            cur = Row({k: v for k, v in cur.values.items() if k == "sys_id"}, ANY, cur.touched)
            certain = False
            if self.visits[place] > 2 * MAX_PER_RECORD and self.reader:
                self.cannot_read(Unread(f"The rules on {table} keep changing the same record",
                                        "the chain does not settle", chain[-1] if chain else ""))
                return True
        if self.events > MAX_EVENTS:
            self.cannot_read(Unread("The chain of rules is too long to follow", f"more than {MAX_EVENTS} writes"))
            return True

        cur.values["__op"] = frozenset({op})
        cur.values["__table"] = frozenset({table})
        rules = [] if quiet else [r for r in self.book.business if self._on(r, table) and op in r.ops]
        for rule in [r for r in rules if r.when == "before"]:
            cur, certain, stopped = self._rule(rule, table, op, cur, prev, certain, chain)
            if stopped:
                return False
        certain, stopped = self._data_policies(table, op, cur, prev, certain, chain)
        if stopped:
            return False
        if origin:
            origin.certain = certain
            origin.sets = {k: _show(cur.get(k)) for k in sorted(cur.touched)}
            self.add(origin)
        self._store(table, op, cur, certain)
        live = cur  # later "after" rules see what earlier ones did to `current`, though it is not saved
        for rule in rules:
            if rule.when == "after":
                live, _, _ = self._rule(rule, table, op, live, prev, certain, chain)
        for rule in rules:
            if rule.when not in ("before", "after"):
                answer = self._applies(rule, cur, prev, op)
                if answer != NO:
                    self.later.append((rule, table, op, cur, certain and answer == YES, chain))
        if not quiet:
            for n in self.book.notifications:
                if op in n.ops and n.table in self._family(table):
                    answer = evaluate(n.condition, cur, prev, self.user, op == "insert")
                    if answer != NO and (n.table in self.book.lineage(table) or self.reader is None):
                        self._mail(n, table, cur, [], certain and answer == YES, chain, None)
        return True

    def finish(self) -> None:
        while self.later:
            rule, table, op, cur, certain, chain = self.later.popleft()
            self._run(rule, table, cur, None, certain, (*chain, rule.name), op)

    def _family(self, table: str) -> set[str]:
        """Without a record its real table may be one that extends the table named in the script."""
        return set(self.book.lineage(table)) if self.reader else self.book.related(table)

    def _on(self, rule: BusinessRule, table: str) -> bool:
        return rule.table in self._family(table) or rule.table == "global"

    def _applies(self, rule: BusinessRule, cur: Row, prev: Row | None, op: str) -> str:
        answer = evaluate(rule.condition, cur, prev, self.user, op == "insert")
        if answer == NO:
            return NO
        return DEPENDS if rule.needs_role or rule.table not in self.book.lineage(cur.one("__table") or "") else answer

    def _rule(self, rule: BusinessRule, table: str, op: str, cur: Row, prev: Row | None, certain: bool,
              chain: tuple) -> tuple[Row, bool, bool]:
        answer = self._applies(rule, cur, prev, op)
        if answer == NO:
            return cur, certain, False
        sure = certain and answer == YES
        run = self._run(rule, table, cur, prev, sure, (*chain, rule.name), op)
        if run.aborted:
            if run.aborted == YES and sure:
                return cur, certain, True
            certain = False
        return run.cur, certain, False

    def _run(self, rule: BusinessRule, table: str, cur: Row, prev: Row | None, certain: bool, chain: tuple,
             op: str) -> "Run":
        run = Run(self, rule, table, op, cur, prev, certain, chain)
        if rule.condition_script:
            steps = self.book.scripts.read(rule.name, rule.condition_script, expression=True)
            run.steps(steps)
            if run.answer == NO:
                return run
            run.certain = run.certain and run.answer == YES
        if rule.template and rule.when == "before":
            for atom in atoms(parse(rule.template)):
                if atom[0] == "atom" and atom[2] == "=":
                    run.set_field(atom[1], frozenset({atom[3]}), YES if run.certain else DEPENDS, None)
        if rule.aborts and rule.when == "before":
            run.abort(YES if run.certain else DEPENDS, None)
        run.steps(self.book.scripts.read(rule.name, rule.script))
        return run

    def _data_policies(self, table, op, cur, prev, certain, chain) -> tuple[bool, bool]:
        for policy in self.book.data:
            if op == "delete" or not policy.soap:
                continue
            extends = self.reader is None and policy.table in self._family(table)
            if not self.book.applies(policy, table) and not extends:
                continue
            answer = evaluate(policy.condition, cur, prev, self.user, op == "insert")
            broken = {}
            for name, what in policy.fields:
                tree = ("atom", name, "ISEMPTY" if what == "mandatory" else "CHANGES", "", "cur")
                broken[name, what] = evaluate(tree, cur, prev, None, op == "insert")
            if answer == NO or not set(broken.values()) - {NO}:
                continue
            sure = certain and answer == YES and YES in broken.values()
            says = [f"{self.book.label(table, f)} is {what}" for (f, what), e in broken.items() if e != NO]
            self.add(Effect("abort", table, cur.one("sys_id"), _label(cur), sure, rule=policy.name, name=policy.name,
                            where=text(policy.condition), chain=chain, policy=True,
                            empty=[f for (f, what), e in broken.items() if what == "mandatory" and e != NO],
                            message=f"The data policy '{policy.name}' says {', '.join(says)}"))
            if sure:
                return certain, True
            certain = False
        return certain, False

    # --- records
    def _store(self, table: str, op: str, cur: Row, certain: bool) -> None:
        if self.reader is None:
            return
        self.touched |= cur.touched
        if cur.widened:
            self.touched.add("*")
        sys_id = cur.one("sys_id")
        if op == "insert":
            self.added.append((table, cur, certain))
        elif sys_id:
            old = self.changed.get((table, sys_id))
            if op == "delete":
                self.changed[table, sys_id] = None if certain else cur
                self.touched.add("*")
            else:
                self.changed[table, sys_id] = cur if certain or old is None else \
                    old.write({k: cur.get(k) for k in cur.touched}, maybe=True)

    def row(self, table: str, values: dict) -> Row:
        known = self.changed.get((table, values.get("sys_id", "")))
        return Row(known.values, known.default) if known else Row({k: _plain(v) for k, v in values.items()})

    def find(self, table: str, terms: list, exact: bool) -> list[tuple[Row, bool, str]] | None:
        """(record, certain, its table) for a query, on the state this write has reached. None: too many to follow."""
        sent, local = [], []
        for term in terms:
            leaves = [a for alternative in term for a in atoms(alternative)]
            ok = len(term) == 1 and term[0][0] != "or" and not self._stale(leaves) and _encode(term[0])
            (sent if ok else local).append(term)
        query = "^".join(filter(None, (_encode(t[0]) for t in sent)))
        try:
            self.reads += 1
            found = self.reader.query(table, query, MAX_ROWS)
        except TooMany:
            return None
        out = []
        condition = ("and", [t[0] if len(t) == 1 else ("or", t) for t in local]) if local else TRUE
        for values in found:
            real = values.get("sys_class_name") or table
            if self.changed.get((real, values.get("sys_id", "")), 0) is None:
                continue
            row = self.row(real, values)
            answer = evaluate(condition, row, None, self.user)
            if answer != NO:
                out.append((row, exact and answer == YES, real))
        whole = ("and", [t[0] if len(t) == 1 else ("or", t) for t in terms]) if terms else TRUE
        for real, row, certain in self.added:
            if table in self.book.lineage(real) and (answer := evaluate(whole, row, None, self.user)) != NO:
                out.append((row, exact and certain and answer == YES, real))
        return out

    def _stale(self, leaves: list) -> bool:
        return "*" in self.touched or any(
            a[0] == "unknown" or set(a[1].split(".")) & self.touched for a in leaves)

    def _mail(self, n, table: str, row: Row, parms: list, certain: bool, chain: tuple, step: Step | None) -> None:
        people: set | None = set()
        words = []
        for name in n.recipient_fields:
            values = row.get(name)
            words.append(self.book.label(table, name))
            people = None if values is ANY or people is None else people | values
        for on, i in ((n.parm1, 0), (n.parm2, 1)):
            if on and i < len(parms):
                values, shown = parms[i]
                words.append(shown)
                people = None if values is ANY or people is None else people | values
        people = None if people is None else people | set(n.users)
        words += [f"{len(n.users)} named people"] if n.users else []
        for group in n.groups:
            words.append(f"everyone in group {group[:8]}")
            people = None if people is None else self._members(group, people)
        people = sorted({p.strip() for v in people for p in v.split(",") if p.strip()}) if people is not None else None
        self.add(Effect("email", table, row.one("sys_id"), _label(row), certain and people is not None,
                        rule=chain[-1] if chain else n.name, name=n.name, people=people, to=", ".join(words),
                        script=step.script if step else "", line=step.line if step else None,
                        code=step.code if step else "", chain=chain))

    def _members(self, group: str, people: set) -> set | None:
        if self.reader is None:
            return None
        try:
            return people | {m.get("user", "") for m in self.reader.query("sys_user_grmember", f"group={group}", 200)}
        except TooMany:
            return None

    def reference(self, table: str, name: str) -> str:
        return self.book.reference(table, name)


class Run:
    """One rule script on one record."""

    def __init__(self, walk: Walk, rule: BusinessRule, table: str, op: str, cur: Row, prev: Row | None,
                 certain: bool, chain: tuple):
        self.walk, self.rule, self.table, self.op = walk, rule, table, op
        self.cur, self.prev, self.certain, self.chain = cur, prev, certain, chain
        self.past: dict = {}  # earlier values of fields this script has set: a variable may still hold them
        self.checks: dict[int, str] = {}
        self.found: dict[str, Found] = {}
        self.aborted = ""
        self.answer = YES

    # --- values
    def values(self, value: Text, bind: dict | None = None):
        out: set = set()
        for alt in value.alts:
            texts = {""}
            for part in alt:
                more = {part[1]} if part[0] == "c" else ANY if part[0] == "any" else self._ref(part, bind or {})
                if more is ANY or len(texts) * len(more) > 600:
                    return ANY
                texts = {a + b for a in texts for b in more}
            out |= texts
        return frozenset(out) if len(out) <= 600 else ANY

    def _ref(self, part: tuple, bind: dict):
        _, root, path = part
        if path == ("__user",):
            return ANY if self.walk.user is None else {self.walk.user}
        if root == "cur":
            rows, table = [self.cur], self.table
            if len(path) == 1 and path[0] in self.past:
                old, now = self.past[path[0]], self.cur.get(path[0])
                return ANY if old is ANY or now is ANY else old | now
        elif root == "prev":
            rows, table = [self.prev or Row(default=ANY)], self.table
        elif root in bind:
            rows, table = [bind[root]], bind[root].one("__table") or ""
        elif root in self.found:
            rows, table = [r for r, _ in self.found[root].rows], self.found[root].table
        else:
            return ANY
        out: set = set()
        for row in rows:
            values = self._follow(table, row, path)
            if values is ANY:
                return ANY
            out |= values
        return out or {""}

    def _follow(self, table: str, row: Row, path: tuple):
        values = row.get(path[0])
        if len(path) == 1 or values is ANY:
            return values
        target = self.walk.reference(table, path[0])
        if self.walk.reader is None or not target or len(values) > 20:
            return ANY
        out: set = set()
        for sys_id in values:
            if not sys_id:
                out.add("")
                continue
            self.walk.reads += 1
            other = self.walk.reader.get(target, sys_id)
            if other is None:
                return ANY
            more = self._follow(target, self.walk.row(target, other), path[1:])
            if more is ANY:
                return ANY
            out |= more
        return out

    # --- conditions
    def check(self, tree: tuple) -> str:
        if tree[0] == "negated":
            return {YES: NO, NO: YES}.get(self.checks.get(tree[1], DEPENDS), DEPENDS)
        cur = self.cur
        if self.past:
            cur = Row(cur.values, cur.default, cur.touched)
            for name, old in self.past.items():
                now = cur.get(name)
                cur.values[name] = ANY if old is ANY or now is ANY else old | now
        prev = self.prev or Row(default=ANY)
        return evaluate(self._rows(tree), cur, prev, self.walk.user, self.op == "insert" and self.prev is None)

    def _rows(self, tree: tuple) -> tuple:
        if tree[0] in ("and", "or"):
            return (tree[0], [self._rows(t) for t in tree[1]])
        if tree[0] == "not":
            return ("not", self._rows(tree[1]))
        if tree[0] != "rows":
            return tree
        found = self.found.get(tree[1])
        if found is None or self.walk.reader is None:
            return MAYBE_TREE
        return ("not", TRUE) if not found.rows else TRUE if any(c for _, c in found.rows) else MAYBE_TREE

    def guard(self, step: Step) -> str:
        answers = {self.checks.get(g, DEPENDS) for g in step.guards}
        return NO if NO in answers else DEPENDS if DEPENDS in answers else YES

    # --- steps
    def steps(self, steps: list[Step]) -> None:
        for s in steps:
            answer = self.guard(s)
            if s.kind == "check":
                self.checks[s.data["id"]] = NO if answer == NO else self.check(s.data["tree"])
                continue
            if answer == NO:
                continue
            getattr(self, "do_" + s.kind)(s, answer if self.certain else DEPENDS)

    def do_answer(self, s: Step, _: str) -> None:
        self.answer = self.check(s.data["tree"])

    def do_unread(self, s: Step, _: str) -> None:
        self.walk.cannot_read(Unread(s.data["what"] or s.code or s.script, s.data["why"], self.rule.name, s.script,
                                     s.line, s.code))
        self.certain = False
        self.cur = self.cur.widen()
        self.past = {}

    def _blind(self, s: Step, why: str) -> None:
        self.walk.cannot_read(Unread(s.code, why, self.rule.name, s.script, s.line, s.code))

    def do_set(self, s: Step, answer: str) -> None:
        self.set_field(s.data["field"], self.values(s.data["value"]), answer, s)

    def set_field(self, name: str, values, answer: str, s: Step | None) -> None:
        old = self.cur.get(name)
        self.past[name] = ANY if old is ANY or self.past.get(name, frozenset()) is ANY else \
            old | self.past.get(name, frozenset())
        self.cur = self.cur.write({name: values}, maybe=answer != YES)
        if self.rule.when == "before" and not _same(old, values):
            self.walk.add(Effect("field", self.table, self.cur.one("sys_id"), _label(self.cur), answer == YES,
                                 rule=self.rule.name, script=s.script if s else self.rule.name,
                                 line=s.line if s else None, code=s.code if s else "", name=name,
                                 sets={name: _show(values)}, chain=self.chain))

    def do_abort(self, s: Step, answer: str) -> None:
        if self.rule.when == "before":
            self.abort(answer, s)

    def abort(self, answer: str, s: Step | None) -> None:
        self.aborted = YES if YES in (answer, self.aborted) else DEPENDS
        trees = [self.rule.condition] if self.rule.query else []
        trees += [t for g in (s.guards if s else ()) for t in [self._tree(s, g)] if t]
        why = [text(t) for t in trees]
        empty = [a[1] for t in trees for a in atoms(t) if a[0] == "atom" and a[2] == "ISEMPTY"]
        self.walk.add(Effect("abort", self.table, self.cur.one("sys_id"), _label(self.cur), answer == YES,
                             rule=self.rule.name, script=s.script if s else self.rule.name,
                             line=s.line if s else None, code=s.code if s else "", name=self.rule.name,
                             where=" and ".join(why), chain=self.chain, empty=empty,
                             message=f"Rule '{self.rule.name}' stops it"))

    def _tree(self, s: Step, guard: int) -> tuple | None:
        steps = self.walk.book.scripts.read(self.rule.name, self.rule.script)
        tree = next((c.data["tree"] for c in steps if c.kind == "check" and c.data["id"] == guard), None)
        return tree if tree and tree[0] in ("atom", "and", "or", "not") else None

    def do_rest(self, s: Step, answer: str) -> None:
        self.walk.add(Effect("rest", self.table, self.cur.one("sys_id"), _label(self.cur), answer == YES,
                             rule=self.rule.name, script=s.script, line=s.line, code=s.code, name=s.data["name"],
                             chain=self.chain))

    def do_event(self, s: Step, answer: str) -> None:
        names = self.values(s.data["name"])
        if names is ANY:
            self._blind(s, "the event name is built at run time")
            return
        record: Rec | None = s.data["record"]
        targets = [({}, self.cur, self.table, True)]
        if record is not None and record.root not in ("cur", "prev"):
            targets = [({record.root: r}, r, r.one("__table") or "", c and record.each)
                       for r, c in self._rows_of(record, s)]
        for event in names:
            listeners = [n for n in self.walk.book.notifications if n.event == event]
            for script in self.walk.book.event_scripts.get(event, []):
                self.walk.cannot_read(Unread(f"Script action '{script}'", f"it runs on the event '{event}'",
                                             self.rule.name, s.script, s.line, s.code))
            if not listeners and event not in self.walk.book.event_scripts:
                self.walk.cannot_read(Unread(f"Event '{event}'", "nothing in the export listens to it",
                                             self.rule.name, s.script, s.line, s.code, blocking=False))
            for bind, row, table, sure in targets:
                parms = [(self.values(p, bind), self._parm_words(p, table)) for p in s.data["parms"]]
                for n in listeners:
                    fits = evaluate(n.condition, row, None, self.walk.user)
                    if fits != NO:
                        certain = sure and answer == YES and fits == YES and len(names) == 1
                        self.walk._mail(n, table, row, parms, certain, self.chain, s)

    def _parm_words(self, value: Text, table: str) -> str:
        part = value.alts[0][0] if value.alts[0] else ("any",)
        if part[0] != "ref":
            return "an address set in the script"
        words, at = [], table
        for name in part[2]:
            words.append(self.walk.book.label(at, name) if at else name)
            at = self.walk.reference(at, name) if at else ""
        return " > ".join(words)

    def _table(self, rec: Rec, s: Step) -> str | None:
        tables = self.values(rec.table)
        tables = tables if tables is ANY else tables - {""}
        if tables is ANY or len(tables) > 1:
            self._blind(s, "the table name is built at run time")
            return None
        return next(iter(tables), None)

    def terms(self, rec: Rec) -> list | None:
        """The query as [[tree, or tree, ...], ...] with the values filled in. None: a part is not known."""
        out, exact = [], rec.exact
        for term in rec.query:
            trees = []
            for part in term or [None]:
                if part is None:
                    exact, trees = False, []
                    break
                values = self.values(part[-1])
                if part[0] == "encoded":
                    if values is ANY or len(values) != 1:
                        exact, trees = False, []
                        break
                    trees.append(parse(next(iter(values))))
                    continue
                tree, whole = _tree(part, values)
                exact = exact and whole
                if tree is None:
                    trees = []
                    break
                trees.append(tree)
            if trees:
                out.append(trees)
        self.exact = exact
        return out

    def do_query(self, s: Step, answer: str) -> None:
        rec: Rec = s.data["rec"]
        table = self._table(rec, s)
        if table is None:
            return
        terms = self.terms(rec)
        if self.walk.reader is None:
            known = {t[0][1]: frozenset({t[0][3]}) for t in terms if len(t) == 1 and t[0][0] == "atom"
                     and t[0][2] == "=" and not t[0][3].startswith("javascript:")}
            rows = [(Row(known | {"__table": frozenset({table})}, ANY), False)]
        else:
            loose = [a for t in terms for tree in t for a in atoms(tree)]
            if s.data["loop"] and self.walk._stale(loose):
                self._blind(s, "the loop changes the records that its own query looks for")
            got = self.walk.find(table, terms, self.exact and answer == YES)
            if got is None:
                self._blind(s, f"it selects more than {MAX_ROWS} records")
                return
            rows = []
            for row, sure, real in got:
                row.values["__table"] = frozenset({real})
                rows.append((row, sure))
        old = self.found.get(rec.root)
        if old and (s.data["loop"] or answer != YES):
            rows = [(r, False) for r, _ in old.rows + rows]
        self.found[rec.root] = Found(rows, table)

    def _rows_of(self, rec: Rec, s: Step) -> list:
        if rec.root in self.found:
            rows = self.found[rec.root].rows
            return [(r, c and (rec.each or len(rows) == 1)) for r, c in rows]
        table = self._table(rec, s)
        return [(Row({"__table": table}, ANY), False)] if table else []

    def do_write(self, s: Step, answer: str) -> None:
        rec: Rec = s.data["rec"]
        op = s.data["op"]
        if rec.root == "cur":
            self._write_current(s, op, answer)
            return
        table = self._table(rec, s)
        if table is None:
            return
        where = " and ".join(self._query_words(rec))
        if op == "insert":
            row = Row(default=ANY if not rec.fresh else frozenset({""}))
            row.values["sys_id"] = ANY
            self._apply(s, op, table, row, None, rec, answer == YES and not s.data["loop"], where)
            return
        for row, sure in self._rows_of(rec, s):
            self._apply(s, op, row.one("__table") or table, row, row, rec, sure and answer == YES, where)

    def _apply(self, s: Step, op: str, table: str, row: Row, prev: Row | None, rec: Rec, certain: bool,
               where: str) -> None:
        if self.walk.reader and row.one("sys_id"):
            now = self.walk.changed.get((table, row.one("sys_id")), row)
            if now is None:
                return
            row = prev = Row(now.values, now.default)
        cur = Row(row.values, row.default)
        for name, (value, always) in rec.sets.items():
            if op != "delete":
                cur = cur.write({name: self.values(value, {rec.root: row})}, maybe=not always)
        if op == "update" and all(_same(cur.get(f), row.get(f)) for f in cur.touched):
            return
        effect = Effect(op, table, row.one("sys_id"), _label(row), rule=self.rule.name, script=s.script, line=s.line,
                        code=s.code, where=where, each=rec.each, chain=self.chain)
        self.walk.write(table, op, cur, prev, certain, self.chain, effect, rec.quiet)

    def _write_current(self, s: Step, op: str, answer: str) -> None:
        if op == "update":
            self.walk.add(Effect("loop", self.table, self.cur.one("sys_id"), _label(self.cur), False,
                                 rule=self.rule.name, script=s.script, line=s.line, code=s.code, chain=self.chain,
                                 message="The rule saves the record it runs on, which starts the rules again"))
        rec: Rec = s.data["rec"]
        effect = Effect(op, self.table, None if op == "insert" else self.cur.one("sys_id"), _label(self.cur),
                        rule=self.rule.name, script=s.script, line=s.line, code=s.code, chain=self.chain)
        cur = Row(self.cur.values, self.cur.default, self.cur.touched)
        cur.widened = self.cur.widened
        if op == "insert":
            cur.values["sys_id"] = ANY
        prev = self.prev if self.rule.when == "before" else None
        self.walk.write(self.table, op, cur, prev or Row(default=ANY), False, self.chain, effect, rec.quiet)

    def _query_words(self, rec: Rec) -> list[str]:
        out = []
        for term in rec.query:
            if not term:
                out.append("a condition set at run time")
                continue
            words = []
            for part in term:
                if part[0] == "encoded":
                    words.append("the query in the script")
                    continue
                value = part[2].alts[0][0] if len(part[2].alts) == 1 and part[2].alts[0] else ("any",)
                shown = value[1] if value[0] == "c" else "a value set at run time"
                if value[0] == "ref":
                    shown = "this record" if value[2] == ("sys_id",) and value[1] == "cur" else ".".join(value[2])
                words.append(text(("atom", part[0], part[1], shown, "cur")))
            out.append(" or ".join(words))
        return out


def _tree(part: tuple, values) -> tuple[tuple | None, bool]:
    name, op, _ = part
    if values is ANY:
        return None, False
    if op.upper() in ("CONTAINS", "DOES NOT CONTAIN"):
        op = "LIKE" if op.upper() == "CONTAINS" else "NOT LIKE"
    found = parse(f"{name}{op}{next(iter(values))}") if len(values) == 1 else None
    if found and found[0] == "atom":
        return found, True
    if len(values) > 1 and op == "=" and not any("," in v or "^" in v for v in values):
        return ("atom", name, "IN", ",".join(sorted(values)), "cur"), False
    return None, False


def _encode(tree: tuple) -> str:
    if tree[0] == "atom" and "^" not in tree[3]:
        return tree[1] + tree[2] + tree[3]
    if tree[0] == "and":
        parts = [_encode(t) for t in tree[1]]
        return "^".join(parts) if all(parts) else ""
    return ""


def _same(a, b) -> bool:
    return a is not ANY and b is not ANY and len(a) == 1 and a == b


def _label(row: Row) -> str:
    return row.one("number") or row.one("name") or ""


def _show(values) -> str:
    return "set at run time" if values is ANY else " or ".join(sorted(v or "empty" for v in values)[:4])


def _plain(value) -> str:
    if isinstance(value, dict):  # a reference field of the Table API
        value = value.get("value", "")
    return "" if value is None else str(value)
