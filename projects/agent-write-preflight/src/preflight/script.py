"""Reads one rule script and lists what it can do to other records, mail and other systems.

The script is parsed, never run. The reader walks the syntax tree in order and keeps, for each variable, the values it
can hold. Its result is a list of steps (ask for records, write, queue an event, call out, stop the write) with the
conditions they stand under. Everything it does not understand becomes an "unread" step with the line: a reader that
guesses would report a script as harmless when it is not.
"""
from dataclasses import dataclass, field, replace

import tree_sitter_javascript
from tree_sitter import Language, Node, Parser

from .conditions import FALSE, TRUE, conj
from .conditions import MAYBE_TREE as MAYBE

PARSER = Parser(Language(tree_sitter_javascript.language()))
MAX_SCRIPT = 200_000
MAX_NODES = 60_000
MAX_DEPTH = 25

SAFE_GS = set("""info log warn error debug print addInfoMessage addErrorMessage getMessage getProperty hasRole
    hasRoleExactly getUserID getUserName getUserDisplayName getUser now nowDateTime nowNoTZ nil daysAgo daysAgoStart
    daysAgoEnd hoursAgo minutesAgo beginningOfToday endOfToday isInteractive isLoggedIn generateGUID tableExists
    getSessionID dateDiff urlEncode urlDecode base64Encode xmlToJSON""".split())
SAFE_METHODS = set("""toString toLowerCase toUpperCase trim split join push pop shift unshift slice splice concat
    indexOf lastIndexOf includes charAt charCodeAt substring substr replace replaceAll match search test startsWith
    endsWith padStart padEnd repeat reverse sort keys length toFixed getTime getFullYear getMonth getDate getHours
    getMinutes getDay toISOString getDisplayValue getDisplayValueInternal getValue getNumericValue getLocalTime
    getLocalDate getHourLocalTime getDayOfWeekLocalTime getDayOfWeek getByFormat getDate getTime addSeconds addDays
    addDaysLocalTime addDaysUTC addMonths addMonthsLocalTime compareTo before after getID getName getFullName
    getEmail getDisplayName getFirstName getLastName isMemberOf hasRole getRoles getStatusCode getBody haveError
    getErrorMessage getHeader floor ceil round abs max min pow random stringify parse isArray fromCharCode now
    nil getLabel getED""".split())
READS_IN_SCRIPTS = [
    "current and previous: fields, setValue, getValue, changes(), changesTo(), changesFrom(), nil(), operation()",
    "GlideRecord: addQuery, addEncodedQuery, get, next, insert, update, updateMultiple, deleteRecord, deleteMultiple",
    "gs.eventQueue and the notifications behind the event", "RESTMessageV2 and SOAPMessageV2: that a call goes out",
    "setAbortAction", "current.update() inside a rule", "script includes that are in the export"]
CALLBACKS = {"forEach", "map", "filter", "some", "every", "reduce", "find", "sort", "findIndex"}
PLAIN_GLOBALS = {"String", "Math", "JSON", "Number", "Boolean", "Array", "Date", "RegExp", "Object", "NaN", "Infinity",
                 "GlideDateTime", "GlideDate", "GlideTime", "GlideDuration"}
PLAIN_FUNCTIONS = {"parseInt", "parseFloat", "isNaN", "isFinite", "encodeURIComponent", "decodeURIComponent"}
PLATFORM = PLAIN_GLOBALS | PLAIN_FUNCTIONS | {"gs", "GlideRecord", "GlideRecordSecure", "Class", "sn_ws"}
REST = {"RESTMessageV2", "SOAPMessageV2", "RESTMessage", "SOAPMessage", "GlideHTTPRequest"}
RECORD_READS = set("""getUniqueValue getTableName getRecordClassName getRowCount isValidRecord isValid isValidField
    isActionAborted canRead canWrite canCreate canDelete getLink getClassDisplayValue getDisplayValue getElement
    getValue getEncodedQuery orderBy orderByDesc autoSysFields setNewGuid getLastErrorMessage""".split())


@dataclass(frozen=True)
class Text:
    """A string or number. Each alternative is a tuple of parts: ("c", text), ("ref", root, path) or ("any",)."""
    alts: tuple
    number: bool = False
    element: bool = False  # a live field object, always truthy in JavaScript
    null: bool = False


@dataclass(frozen=True)
class Bool:
    tree: tuple


@dataclass(frozen=True)
class Either:
    options: tuple


class Unknown:
    pass


@dataclass(eq=False)
class Rec:
    root: str  # "cur", "prev" or a number for a GlideRecord
    table: Text
    path: tuple = ()
    query: list = field(default_factory=list)
    exact: bool = True  # False when a condition may be missing from `query`
    sets: dict = field(default_factory=dict)  # field: (value, where it was set); once frozen, (value, always set?)
    quiet: object = None  # where setWorkflow(false) was called
    each: bool = False
    advanced: object = None
    query_loop: int = 0
    fresh: bool = True


@dataclass(eq=False)
class OrTerm:
    rec: Rec
    index: int


@dataclass(eq=False)
class Obj:
    fields: dict = field(default_factory=dict)
    path: tuple = ()
    proto: "Obj | None" = None
    open: bool = False

    def get(self, name: str):
        seen, o = 0, self
        while o and seen < 10:
            if name in o.fields:
                return o.fields[name]
            o, seen = o.proto, seen + 1
        return None


@dataclass(eq=False)
class Fn:
    node: Node
    scope: "Scope"
    source: "Source"
    this: object = None
    proto: Obj = field(default_factory=Obj)


@dataclass(frozen=True)
class Builtin:
    name: str


@dataclass(eq=False)
class Method:
    owner: object
    name: str


@dataclass(eq=False)
class Outgoing:
    name: Text


@dataclass(eq=False)
class Source:
    name: str
    lines: list
    data: bytes


@dataclass(eq=False)
class Scope:
    parent: "Scope | None"
    names: dict = field(default_factory=dict)
    paths: dict = field(default_factory=dict)

    def owner(self, name: str) -> "Scope | None":
        s = self
        while s and name not in s.names:
            s = s.parent
        return s


@dataclass
class Step:
    kind: str  # check, query, write, event, rest, abort, set, unread
    script: str
    line: int
    code: str
    guards: tuple = ()
    data: dict = field(default_factory=dict)


UNKNOWN = Unknown()
SEEN = Unknown()  # unknown, and already reported


def one(part: tuple) -> tuple:
    return ((part,),)


def const(value, number: bool = False) -> Text:
    return Text(one(("c", str(value))), number)


def ref(root: str, *path: str, element: bool = False) -> Text:
    return Text(one(("ref", root, tuple(path))), element=element)


PLAIN = Text(one(("any",)))
NULL = Text(one(("c", "")), null=True)


def constants(value) -> list[str] | None:
    """The values, when all are written in the script."""
    if isinstance(value, Bool) and value.tree in (TRUE, FALSE):
        return ["true" if value.tree == TRUE else "false"]
    if not isinstance(value, Text) or any(p[0] != "c" for alt in value.alts for p in alt):
        return None
    return ["".join(p[1] for p in alt) for alt in value.alts]


def single(value) -> str | None:
    found = constants(value)
    return found[0] if found and len(found) == 1 else None


def union(a, b):
    if a is b or a == b:
        return a
    if isinstance(a, Text) and isinstance(b, Text):
        alts = tuple(dict.fromkeys(a.alts + b.alts))
        return Text(alts, a.number and b.number, null=a.null or b.null) if len(alts) <= 8 else PLAIN
    if isinstance(a, (Text, Bool)) and isinstance(b, (Text, Bool)):
        return PLAIN
    options = []
    for v in (a, b):
        options += [o for o in (v.options if isinstance(v, Either) else (v,)) if o not in options]
    return Either(tuple(options)) if len(options) <= 6 else UNKNOWN


NEVER = ("never",)


class TooBig(Exception):
    pass


class Stop(Exception):
    """A construct that may change what later code means; nothing after it can be trusted."""


class ScriptBook:
    def __init__(self, includes: dict[str, str]):
        self.includes = includes
        self.cache: dict = {}

    def read(self, name: str, text: str, expression: bool = False) -> list[Step]:
        key = (name, text, expression)
        if key not in self.cache:
            self.cache[key] = Reader(self).run(name, text, expression)
        return self.cache[key]

    def read_include(self, name: str) -> list[Step]:
        """Every function of an include on its own, to count how much of it is understood."""
        return Reader(self).run_all(name, self.includes[name])


class Reader:
    def __init__(self, book: ScriptBook):
        self.book = book
        self.steps: list[Step] = []
        self.guards: list[int] = []
        self.path: list = []
        self.loop = 0
        self.count = 0
        self.nodes = 0
        self.stack: list = []
        self.source: Source = None
        self.globals = Scope(None)
        self.loaded: dict = {}
        self.node: Node = None

    # --- entry points
    def _start(self, name: str, text: str) -> Node | None:
        self.source = Source(name, text.splitlines(), text.encode())
        self.globals.names = {"current": Rec("cur", ref("cur", "__table")), "previous": Rec("prev", PLAIN)}
        if len(text) > MAX_SCRIPT:
            self.unread(None, "the script is too large to read")
            return None
        root = PARSER.parse(self.source.data).root_node
        if root.has_error:
            self.unread(_first_error(root), "the script has a syntax error")
            return None
        return root

    def _guarded(self, work) -> list[Step]:
        try:
            work()
        except (TooBig, RecursionError):
            self.unread(self.node, "the script is too long or too deeply nested to follow")
        except Stop:
            pass
        return self.steps

    def run(self, name: str, text: str, expression: bool = False) -> list[Step]:
        root = self._start(name, text)
        if root is None:
            return self.steps

        def work():
            if expression:
                statements = root.named_children
                value = UNKNOWN
                for s in statements:
                    value = self.eval(s.named_children[0]) if s.type == "expression_statement" else self.exec(s)
                answer = self.globals.names.get("answer")
                self.step("answer", None, tree=self.truth(value if answer is None else answer))
            else:
                self.block(root.named_children, self.globals)
        return self._guarded(work)

    def run_all(self, name: str, text: str) -> list[Step]:
        root = self._start(name, text)
        if root is None:
            return self.steps

        def work():
            self.block(root.named_children, self.globals)
            for value in list(self.globals.names.values()):
                functions = [value] if isinstance(value, Fn) else []
                holder = value.proto if isinstance(value, Fn) else value if isinstance(value, Obj) else None
                for f in (holder.fields.values() if holder else ()):
                    functions += [f] if isinstance(f, Fn) else []
                this = Obj(proto=holder) if holder else UNKNOWN
                start = holder.get("initialize") if holder else None
                if isinstance(start, Fn):
                    self.call_fn(start, [], this)
                for f in functions:
                    self.call_fn(f, [PLAIN] * 8, this)
        return self._guarded(work)

    # --- recording
    def step(self, kind: str, node: Node | None, **data) -> None:
        line = node.start_point[0] + 1 if node else 1
        lines = self.source.lines
        code = lines[line - 1].strip()[:200] if 0 < line <= len(lines) else ""
        self.steps.append(Step(kind, self.source.name, line, code, tuple(self.guards), data))

    def unread(self, node: Node | None, why: str, what: str = "") -> None:
        self.step("unread", node, why=why, what=what)

    def text(self, node: Node) -> str:
        return self.source.data[node.start_byte:node.end_byte].decode(errors="replace")

    def push(self, tree: tuple, node: Node, mark: str) -> int:
        self.count += 1
        self.step("check", node, id=self.count, tree=tree)
        self.guards.append(self.count)
        self.path.append((node.id, mark, self.source.name))
        return self.count

    def pop(self, n: int = 1) -> None:
        del self.guards[-n:], self.path[-n:]

    def strong(self, path: tuple) -> bool:
        """True when every run that has the thing created at `path` also passes here."""
        return path[:len(self.path)] == tuple(self.path)

    # --- statements. Each returns True when a run may leave the block there.
    # TRUE when it always leaves, ("negated", id) when it leaves unless that check fails, False when it never does.
    def block(self, nodes: list[Node], scope: Scope):
        self.scope = scope
        return self.inner(nodes)

    def inner(self, nodes: list[Node]):
        for n in nodes:
            if n.type == "function_declaration":
                self.declare(self.scope, self.text(n.child_by_field_name("name")), Fn(n, self.scope, self.source))
        pushed, left = 0, False
        for n in nodes:
            leaves = self.exec(n)
            if leaves == TRUE:
                left = TRUE
                break
            if leaves:
                left = True
                self.push(leaves if isinstance(leaves, tuple) else MAYBE, n, "after")
                pushed += 1
        if pushed:
            self.pop(pushed)
        return left

    def exec(self, n: Node):
        self.tick(n)
        kind = n.type
        handler = getattr(self, f"x_{kind}", None)
        if handler:
            return handler(n)
        if kind in ("function_declaration", "empty_statement", "comment", "hash_bang_line"):
            return False
        self.unread(n, "this kind of statement is not read", kind)
        return False

    def tick(self, n: Node) -> None:
        self.nodes += 1
        self.node = n
        if self.nodes > MAX_NODES:
            raise TooBig

    def x_expression_statement(self, n):
        self.eval(n.named_children[0])
        return False

    def x_statement_block(self, n):
        return self.inner(n.named_children)

    def x_variable_declaration(self, n):
        for d in n.named_children:
            if d.type != "variable_declarator":
                continue
            name, value = d.child_by_field_name("name"), d.child_by_field_name("value")
            if name.type != "identifier":
                self.unread(d, "this kind of statement is not read", "destructuring")
                continue
            self.declare(self.scope, self.text(name), self.eval(value) if value else NULL, fresh=bool(value))
        return False

    x_lexical_declaration = x_variable_declaration

    def declare(self, scope: Scope, name: str, value, fresh: bool = True) -> None:
        if name in scope.names and not fresh:
            return
        if name in scope.names and not self.strong(scope.paths.get(name, ())):
            value = union(scope.names[name], value)
        else:
            scope.paths[name] = tuple(self.path)
        scope.names[name] = value

    def x_if_statement(self, n):
        tree = self.truth(self.eval(n.child_by_field_name("condition")))
        then, other = n.child_by_field_name("consequence"), n.child_by_field_name("alternative")
        first = self.push(tree, n, "then")
        left_then = self.exec(then)
        self.pop()
        left_else = False
        if other:
            self.push(("negated", first), n, "else")
            for child in other.named_children:
                left_else = self.exec(child) or left_else
            self.pop()
        if left_then == TRUE:
            return TRUE if left_else == TRUE else True if left_else else ("negated", first)
        return bool(left_then or left_else)

    def loop_body(self, n: Node, condition, before=None):
        """Reads the body until the variables settle. `condition` is read again before each pass, as the engine does."""
        body = n.child_by_field_name("body")
        uncertain = _leaves_loop(body)
        self.loop += 1
        for attempt in range(3):
            snapshot = self.fingerprint()
            tree = condition()
            self.push(MAYBE if attempt else tree, n, "loop")
            if uncertain:
                self.push(MAYBE, body, "leaves")
            if before:
                before()
            self.exec(body)
            step = n.child_by_field_name("increment")
            if step:
                self.eval(step)
            self.pop(2 if uncertain else 1)
            changed = self.changed(snapshot)
            if not changed:
                break
            if attempt == 1:
                for scope, name in changed:
                    old = scope.names[name]
                    scope.names[name] = PLAIN if isinstance(old, (Text, Bool)) else UNKNOWN
        self.loop -= 1
        return "return" in uncertain

    def fingerprint(self) -> list:
        out, scope = [], self.scope
        while scope:
            out.append((scope, dict(scope.names)))
            scope = scope.parent
        return out

    def changed(self, before: list) -> list:
        return [(scope, name) for scope, names in before for name, value in scope.names.items()
                if name not in names or not (names[name] is value or names[name] == value)]

    def x_while_statement(self, n):
        return self.loop_body(n, lambda: self.truth(self.eval(n.child_by_field_name("condition"), loop=True)))

    def x_do_statement(self, n):
        left = self.loop_body(n, lambda: TRUE)
        self.eval(n.child_by_field_name("condition"))
        return left

    def x_for_statement(self, n):
        start, condition = n.child_by_field_name("initializer"), n.child_by_field_name("condition")
        if start and start.type.endswith("declaration"):
            self.exec(start)
        elif start and start.type != "empty_statement":
            self.eval(start.named_children[0] if start.type == "expression_statement" else start)

        def check():
            if not condition or condition.type == "empty_statement":
                return MAYBE
            inside = condition.named_children[0] if condition.type == "expression_statement" else condition
            tree = self.truth(self.eval(inside, loop=True))
            return tree if tree[0] == "rows" else MAYBE
        return self.loop_body(n, check)

    def x_for_in_statement(self, n):
        self.eval(n.child_by_field_name("right"))
        left = n.child_by_field_name("left")

        def bind():
            if left.type == "identifier":
                self.assign_name(self.text(left), PLAIN, left)
            else:
                self.unread(left, "this kind of loop variable is not read")
        return self.loop_body(n, lambda: MAYBE, bind)

    def x_return_statement(self, n):
        value = self.eval(n.named_children[0]) if n.named_children else NULL
        if self.stack:
            frame = self.stack[-1]
            frame["returned"] = value if frame["returned"] is None else union(frame["returned"], value)
        return TRUE

    def x_throw_statement(self, n):
        self.eval(n.named_children[0])
        return TRUE

    def x_break_statement(self, n):
        return TRUE

    x_continue_statement = x_break_statement

    def x_try_statement(self, n):
        left = self.exec(n.child_by_field_name("body"))
        handler, final = n.child_by_field_name("handler"), n.child_by_field_name("finalizer")
        if handler:
            self.push(MAYBE, handler, "catch")
            name = handler.child_by_field_name("parameter")
            if name:
                self.declare(self.scope, self.text(name), PLAIN)
            left = self.exec(handler.child_by_field_name("body")) and left
            self.pop()
        if final:
            for child in final.named_children:
                left = self.exec(child) or left
        return bool(left)

    def x_switch_statement(self, n):
        self.eval(n.child_by_field_name("value"))
        left = False
        for case in n.child_by_field_name("body").named_children:
            if case.type == "comment":
                continue
            value = case.child_by_field_name("value")
            self.push(MAYBE, case, "case")
            if value:
                self.eval(value)
            body = [c for c in case.named_children if value is None or c.id != value.id]
            left = "return" in _leaves_loop(case) or left
            self.inner(body)
            self.pop()
        return left

    # --- expressions
    def eval(self, n: Node, loop: bool = False):
        self.tick(n)
        if n.type == "parenthesized_expression":
            return self.eval([c for c in n.named_children if c.type != "comment"][0], loop)
        if n.type == "call_expression":
            return self.e_call_expression(n, loop)
        handler = getattr(self, f"e_{n.type}", None)
        if handler:
            return handler(n)
        self.unread(n, "this kind of expression is not read", n.type)
        return SEEN

    def truth(self, value) -> tuple:
        if isinstance(value, Bool):
            return value.tree
        if isinstance(value, Text) and not value.element:
            found = constants(value)
            if found and len(found) == 1:
                return FALSE if found[0] == "" or (value.number and float(found[0] or 0) == 0) else TRUE
            if len(value.alts) == 1 and len(value.alts[0]) == 1 and value.alts[0][0][0] == "ref":
                return self.atom(value.alts[0][0], "ISNOTEMPTY", "")
        return MAYBE

    def atom(self, part: tuple, op: str, value: str) -> tuple:
        _, root, path = part
        return ("atom", ".".join(path), op, value, root) if root in ("cur", "prev") else MAYBE

    def e_string(self, n):
        return const(_unescape(self.text(n)[1:-1]))

    def e_template_string(self, n):
        value, at = const(""), n.start_byte + 1
        for c in n.named_children:
            if c.type == "template_substitution":
                raw = self.source.data[at:c.start_byte].decode(errors="replace")
                value = self.join(self.join(value, const(_unescape(raw))), self.eval(c.named_children[0]))
                at = c.end_byte
        return self.join(value, const(_unescape(self.source.data[at:n.end_byte - 1].decode(errors="replace"))))

    def e_number(self, n):
        raw = self.text(n)
        return const(raw, True) if raw.isdigit() and (raw == "0" or raw[0] != "0") else PLAIN

    def e_true(self, n):
        return Bool(TRUE)

    def e_false(self, n):
        return Bool(FALSE)

    def e_null(self, n):
        return NULL

    e_undefined = e_null

    def e_regex(self, n):
        return PLAIN

    def e_comment(self, n):
        return PLAIN

    def e_this(self, n):
        return self.stack[-1]["this"] if self.stack else UNKNOWN

    def e_sequence_expression(self, n):
        value = PLAIN
        for c in n.named_children:
            value = self.eval(c)
        return value

    def e_array(self, n):
        values = [self.eval(c) for c in n.named_children]
        return PLAIN if all(isinstance(v, (Text, Bool)) for v in values) else UNKNOWN

    def e_function_expression(self, n):
        return Fn(n, self.scope, self.source)

    def e_arrow_function(self, n):
        return Fn(n, self.scope, self.source, this=self.stack[-1]["this"] if self.stack else UNKNOWN)

    def e_object(self, n):
        o = Obj(path=tuple(self.path))
        for c in n.named_children:
            key = c.child_by_field_name("key") or c.child_by_field_name("name")
            if c.type == "comment":
                continue
            if c.type == "shorthand_property_identifier":
                o.fields[self.text(c)] = self.name(self.text(c), c)
            elif c.type in ("pair", "method_definition") and key.type in ("property_identifier", "string", "number"):
                name = self.text(key).strip("'\"")
                if name in ("toString", "valueOf", "toJSON", "__proto__") or self.text(c)[:4] in ("get ", "set "):
                    self.unread(c, "the object changes how values are read", name)
                value = c.child_by_field_name("value")
                o.fields[name] = self.eval(value) if value else Fn(c, self.scope, self.source)
            else:
                self.unread(c, "this kind of expression is not read", c.type)
                o.open = True
        return o

    def e_identifier(self, n):
        return self.name(self.text(n), n)

    def name(self, name: str, n: Node):
        owner = self.scope.owner(name)
        if owner:
            return owner.names[name]
        if name == "undefined":
            return NULL
        if name in PLATFORM | REST:
            return Builtin(name)
        if name in self.book.includes:
            return self.load_include(name)
        self.unread(n, "it is not in the export", name)
        return SEEN

    def load_include(self, name: str):
        if name not in self.loaded:
            self.loaded[name] = UNKNOWN  # an include that names itself while loading
            text = self.book.includes[name]
            source, scope, stack, path, guards = self.source, self.scope, self.stack, self.path, self.guards
            self.source = Source(name, text.splitlines(), text.encode())
            root = PARSER.parse(self.source.data).root_node
            own = Scope(self.globals)
            if root.has_error or len(text) > MAX_SCRIPT:
                self.unread(_first_error(root), "the script include cannot be parsed", name)
                self.loaded[name] = SEEN
            else:
                self.stack, self.path, self.guards = [], [], []
                self.block(root.named_children, own)
                self.loaded[name] = own.names.get(name, SEEN)
                if name not in own.names:
                    self.unread(None, "the script include does not define its own name", name)
            self.source, self.scope, self.stack, self.path, self.guards = source, scope, stack, path, guards
        return self.loaded[name]

    def e_member_expression(self, n):
        return self.member(self.eval(n.child_by_field_name("object")), self.text(n.child_by_field_name("property")), n)

    def e_subscript_expression(self, n):
        owner = self.eval(n.child_by_field_name("object"))
        index = single(self.eval(n.child_by_field_name("index")))
        if index is not None and not isinstance(owner, Text):
            return self.member(owner, index, n)
        return PLAIN if isinstance(owner, (Rec, Text, Bool)) else SEEN if owner is SEEN else UNKNOWN

    def member(self, owner, name: str, n: Node):
        if name in ("constructor", "__proto__", "__defineGetter__", "__defineSetter__"):
            self.unread(n, "it reaches into the script engine", name)
            return SEEN
        if owner is SEEN:
            return SEEN
        if isinstance(owner, Rec):
            if name in RECORD_METHODS or name in RECORD_READS:
                return Method(owner, name)
            if name in owner.sets and owner.root not in ("cur", "prev"):
                return self.now(owner.sets[name])
            return ref(owner.root, name, element=True)
        if isinstance(owner, Text) and owner.element and name not in SAFE_METHODS | ELEMENT_METHODS:
            part = owner.alts[0][0]
            if name == "length":
                return PLAIN
            return ref(part[1], *part[2], name, element=True)
        if isinstance(owner, Obj):
            value = owner.get(name)
            if value is None and name in ("hasOwnProperty", "toString"):
                return Method(PLAIN, "toString")
            if value is None:
                return UNKNOWN if owner.open or owner.proto else NULL
            return Fn(value.node, value.scope, value.source, owner, value.proto) if isinstance(value, Fn) else value
        if isinstance(owner, Fn):
            if name == "prototype":
                return owner.proto
            if name in owner.proto.fields.get("__static__", Obj()).fields:
                return owner.proto.fields["__static__"].fields[name]
        if isinstance(owner, Builtin) and owner.name == "sn_ws" and name in REST:
            return Builtin(name)
        if name == "length" and isinstance(owner, (Text, Unknown)):
            return PLAIN
        return Method(owner, name)

    def e_assignment_expression(self, n):
        left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
        value = self.eval(right)
        self.assign(left, value)
        return value

    def e_augmented_assignment_expression(self, n):
        left = n.child_by_field_name("left")
        old, new = self.eval(left), self.eval(n.child_by_field_name("right"))
        plus = self.text(n.child_by_field_name("operator")) == "+=" and not self.loop
        value = self.join(old, new) if plus else PLAIN
        self.assign(left, value)
        return value

    def e_update_expression(self, n):
        target = n.child_by_field_name("argument")
        self.eval(target)
        self.assign(target, PLAIN)
        return PLAIN

    def assign(self, left: Node, value) -> None:
        if left.type == "parenthesized_expression":
            left = left.named_children[0]
        if left.type == "identifier":
            return self.assign_name(self.text(left), value, left)
        if left.type not in ("member_expression", "subscript_expression"):
            return self.unread(left, "this kind of assignment is not read")
        owner = self.eval(left.child_by_field_name("object"))
        if left.type == "member_expression":
            name = self.text(left.child_by_field_name("property"))
        else:
            name = single(self.eval(left.child_by_field_name("index")))
        if isinstance(owner, Rec):
            if name is None:
                return self.unread(left, "the field name is built at run time")
            return self.set_field(owner, name, value, left)
        if isinstance(owner, Obj):
            if name is None:
                owner.open = True
                owner.fields = dict.fromkeys(owner.fields, UNKNOWN)
            elif name in owner.fields and not self.strong(owner.path):
                owner.fields[name] = self.weak(owner.fields[name], value)
            else:
                owner.fields[name] = value
            return None
        if isinstance(owner, Fn):
            if name == "prototype" and isinstance(value, Obj):
                owner.proto = value
            elif name is not None:
                owner.proto.fields.setdefault("__static__", Obj()).fields[name] = value
            return None
        if isinstance(owner, (Text, Bool)) and not (isinstance(owner, Text) and owner.element):
            return None  # an entry of a plain list or object: its values are already "any"
        if owner is SEEN:
            return None
        self.unread(left, "it changes something outside the script")
        if isinstance(owner, Builtin) or (isinstance(owner, Method) and isinstance(owner.owner, Builtin)):
            raise Stop
        return None

    def assign_name(self, name: str, value, node: Node) -> None:
        owner = self.scope.owner(name)
        if owner is None:
            if name in PLATFORM:
                self.unread(node, "it replaces a part of the platform", name)
                raise Stop
            self.declare(self.globals, name, value)
        elif self.strong(owner.paths.get(name, ())):
            owner.names[name] = value
        else:
            owner.names[name] = union(owner.names[name], value)

    def set_field(self, rec: Rec, name: str, value, node: Node) -> None:
        if rec.root == "prev":
            return
        if name in RECORD_METHODS or name in RECORD_READS:
            self.unread(node, "it replaces a part of the platform", name)
            raise Stop
        value = self.field_value(value)
        if rec.root == "cur":
            self.step("set", node, field=name, value=value)
            return
        where = tuple(self.path)
        if name in rec.sets and not self.strong(rec.sets[name][1]):
            old, before = rec.sets[name]
            value, where = self.weak(old, value), before if self.reached(before) else NEVER
        rec.sets = {**rec.sets, name: (value, where)}

    def reached(self, path) -> bool:
        """True when every run that is here now has also passed `path`."""
        return path is not None and tuple(self.path[:len(path)]) == path

    def now(self, entry: tuple) -> Text:
        return entry[0] if self.reached(entry[1]) else PLAIN

    def weak(self, old, new):
        if old == new or old is new:
            return old
        return PLAIN if self.loop and isinstance(old, Text) and isinstance(new, (Text, Bool)) else union(old, new)

    def field_value(self, value) -> Text:
        if isinstance(value, Bool):
            return const("true") if value.tree == TRUE else const("false") if value.tree == FALSE else PLAIN
        return replace(value, element=False, null=False) if isinstance(value, Text) else PLAIN

    def join(self, a, b) -> Text:
        if NULL in (a, b):
            return PLAIN
        a, b = self.field_value(a), self.field_value(b)
        alts = tuple(x + y for x in a.alts for y in b.alts)
        return Text(alts) if len(alts) <= 8 and max(map(len, alts)) < 40 else PLAIN

    def e_binary_expression(self, n):
        op = self.text(n.child_by_field_name("operator"))
        left = self.eval(n.child_by_field_name("left"))
        if op in ("&&", "||"):
            tree = self.truth(left)
            self.push(tree if op == "&&" else ("not", tree), n, op)
            right = self.eval(n.child_by_field_name("right"))
            self.pop()
            if tree in (TRUE, FALSE):
                return right if (tree == TRUE) == (op == "&&") else left
            if isinstance(left, (Bool, Text)) and isinstance(right, Bool):
                return Bool(conj([tree, right.tree]) if op == "&&" else ("or", [tree, right.tree]))
            if op == "&&":
                return Bool(conj([tree, self.truth(right)])) if isinstance(right, Text) else UNKNOWN
            return union(left, right)
        right = self.eval(n.child_by_field_name("right"))
        if op == "+":
            if isinstance(left, Text) and isinstance(right, Text) and left.number and right.number:
                return PLAIN
            return self.join(left, right)
        if op in ("==", "===", "!=", "!=="):
            tree = self.compare(left, right, len(op) == 3)
            return Bool(tree if op[0] == "=" else tree if tree == MAYBE else ("not", tree))
        if op in ("<", ">", "<=", ">=", "instanceof", "in"):
            return Bool(MAYBE)
        return PLAIN

    def compare(self, a, b, strict: bool) -> tuple:
        if constants(a) is not None and constants(b) is None:
            a, b = b, a
        want = single(b)
        if any(isinstance(v, Text) and v.null for v in (a, b)):
            return MAYBE
        if want is None or not isinstance(b, Text) or not isinstance(a, Text) or len(a.alts) != 1:
            return MAYBE
        if constants(a) is not None:
            same = single(a) == want and a.number == b.number
            return TRUE if same else MAYBE if a.number or b.number else FALSE
        if len(a.alts[0]) != 1 or a.alts[0][0][0] != "ref":
            return MAYBE
        if (strict and (a.element or b.number)) or (b.number and want == "0"):
            return MAYBE
        if want == "":
            return self.atom(a.alts[0][0], "ISEMPTY", "") if a.element else MAYBE
        return self.atom(a.alts[0][0], "#=" if b.number else "=", want)

    def e_unary_expression(self, n):
        op, value = self.text(n.child_by_field_name("operator")), self.eval(n.child_by_field_name("argument"))
        if op == "!":
            tree = self.truth(value)
            return Bool(tree if tree == MAYBE else ("not", tree))
        if op == "-" and single(value) is not None and isinstance(value, Text) and value.number:
            return replace(const("-" + single(value)), number=True)
        if op == "delete" and isinstance(value, (Obj, Fn)):
            self.unread(n, "this kind of expression is not read", "delete")
        return PLAIN if op != "void" else NULL

    def e_ternary_expression(self, n):
        tree = self.truth(self.eval(n.child_by_field_name("condition")))
        self.push(tree, n, "?")
        a = self.eval(n.child_by_field_name("consequence"))
        self.pop()
        self.push(tree if tree == MAYBE else ("not", tree), n, ":")
        b = self.eval(n.child_by_field_name("alternative"))
        self.pop()
        return union(a, b)

    def e_new_expression(self, n):
        target = self.eval(n.child_by_field_name("constructor"))
        args = self.arguments(n)
        if isinstance(target, Builtin):
            if target.name in ("GlideRecord", "GlideRecordSecure"):
                self.count += 1
                table = args[0] if args and isinstance(args[0], Text) else PLAIN
                return Rec(str(self.count), replace(table, element=False), tuple(self.path))
            if target.name in REST:
                names = " ".join(filter(None, (single(a) for a in args[:2])))
                return Outgoing(names or target.name)
            if target.name in PLAIN_GLOBALS:
                return PLAIN
        if isinstance(target, Fn):
            made = Obj(proto=target.proto, path=tuple(self.path))
            start = target.proto.get("initialize")
            if isinstance(start, Fn):
                self.call_fn(start, args, made)
            else:
                self.call_fn(target, args, made)
            return made
        if target is not SEEN:
            self.unread(n, "it creates something this tool does not know", self.text(n)[:60])
        self.escape(args, n)
        return SEEN

    def arguments(self, n: Node) -> list:
        node, out = n.child_by_field_name("arguments"), []
        for c in node.named_children if node else ():
            if c.type == "comment":
                continue
            if c.type == "spread_element":
                self.unread(c, "this kind of expression is not read", c.type)
            else:
                out.append(self.eval(c))
        return out

    # --- calls
    def e_call_expression(self, n, loop: bool = False):
        fn = n.child_by_field_name("function")
        name = self.text(fn)
        if name in ("eval", "Function", "setTimeout", "setInterval") and not self.scope.owner(name):
            self.unread(n, "it runs text as code", name)
            return SEEN
        target = self.eval(fn)
        return self.call(target, self.arguments(n), n, loop)

    def call(self, target, args: list, n: Node, loop: bool = False):
        if isinstance(target, Either):
            value = None
            for option in target.options:
                self.push(MAYBE, n, "either")
                got = self.call(option, args, n)
                self.pop()
                value = got if value is None else union(value, got)
            return value
        if isinstance(target, Fn):
            return self.call_fn(target, args, target.this)
        if isinstance(target, Builtin):
            if target.name in PLAIN_FUNCTIONS | {"String", "Number", "Boolean", "Date"}:
                if target.name == "String" and args and isinstance(args[0], Text):
                    return replace(args[0], element=False, number=False)
                return PLAIN
        if isinstance(target, Method):
            return self.call_method(target.owner, target.name, args, n, loop)
        if target is not SEEN:
            self.unread(n, "it calls code outside the export", self.text(n.child_by_field_name("function"))[:60])
        self.escape(args, n)
        return SEEN

    def escape(self, args: list, n: Node) -> None:
        for a in args:
            if isinstance(a, Fn):
                self.callback(a, n, UNKNOWN)

    def callback(self, fn: Fn, n: Node, item) -> None:
        self.loop += 1
        self.push(MAYBE, n, "callback")
        for _ in range(2):
            self.call_fn(fn, [item] * 4, UNKNOWN)
        self.pop()
        self.loop -= 1

    def call_fn(self, fn: Fn, args: list, this):
        if sum(f["node"] == fn.node.id and f["source"] is fn.source for f in self.stack) >= 2:
            self.unread(fn.node, "it calls itself, and how often is decided while it runs")
            return SEEN
        if len(self.stack) >= MAX_DEPTH:
            raise TooBig
        scope = Scope(fn.scope)
        params = fn.node.child_by_field_name("parameters") or fn.node.child_by_field_name("parameter")
        names = [params] if params is not None and params.type == "identifier" else \
            [p for p in params.named_children if p.type != "comment"] if params is not None else []
        body = fn.node.child_by_field_name("body")
        source, outer = self.source, self.scope
        self.source, self.scope = fn.source, scope
        for i, p in enumerate(names):
            if p.type != "identifier":
                self.unread(p, "this kind of parameter is not read", p.type)
                continue
            scope.names[self.text(p)] = args[i] if i < len(args) else NULL
            scope.paths[self.text(p)] = tuple(self.path)
        frame = {"node": fn.node.id, "source": fn.source, "this": this, "returned": None}
        self.stack.append(frame)
        if any(c.type in ("async", "*") for c in fn.node.children):
            self.unread(fn.node, "this kind of function is not read", "async or generator")
        if body.type == "statement_block":
            left = self.block(body.named_children, scope)
        else:
            frame["returned"], left = self.eval(body), TRUE
        self.stack.pop()
        self.source, self.scope = source, outer
        value = frame["returned"]
        if value is None:
            return NULL
        return value if left == TRUE or not isinstance(value, (Text, Bool)) else union(value, NULL)

    def call_method(self, owner, name: str, args: list, n: Node, loop: bool):
        for a in args:
            if isinstance(a, Fn) and not (isinstance(owner, Builtin) and owner.name in ("Object", "Class")):
                self.callback(a, n, PLAIN if isinstance(owner, (Text, Bool)) else UNKNOWN)
        if isinstance(owner, Either):
            return self.call(Either(tuple(self.member(o, name, n) for o in owner.options)), args, n)
        if isinstance(owner, Rec):
            return self.call_record(owner, name, args, n, loop)
        if isinstance(owner, Builtin):
            return self.call_builtin(owner.name, name, args, n)
        if isinstance(owner, Outgoing):
            if name in ("execute", "executeAsync", "get", "post", "put", "del"):
                self.step("rest", n, name=owner.name)
            return PLAIN
        if isinstance(owner, OrTerm):
            return self.or_term(owner, name, args, n)
        if isinstance(owner, Text) and owner.element:
            return self.call_element(owner, name, args, n)
        if isinstance(owner, (Text, Bool)) and name in SAFE_METHODS | CALLBACKS:
            if name == "toString" and isinstance(owner, Text):
                return replace(owner, number=False)
            return PLAIN
        self.unread(n, "it calls code outside the export" if isinstance(owner, Unknown) else "this call is not read",
                    self.text(n.child_by_field_name("function"))[:60])
        return SEEN

    def call_builtin(self, owner: str, name: str, args: list, n: Node):
        if owner == "gs":
            if name in ("eventQueue", "eventQueueScheduled"):
                record = args[1] if len(args) > 1 else None
                if not isinstance(record, Rec):
                    if isinstance(record, (Unknown, Either)):
                        self.unread(n, "the record of the event is not known")
                    record = None
                event = args[0] if args else PLAIN
                self.step("event", n, name=self.field_value(event), record=self.freeze(record) if record else None,
                          parms=[self.field_value(a) for a in args[2:4]])
                return PLAIN
            if name == "nil" and args:
                return self.call_element(args[0], "nil", [], n) if isinstance(args[0], Text) else Bool(MAYBE)
            if name == "getUserID":
                return ref("cur", "__user")
            if name in SAFE_GS:
                return Bool(MAYBE) if name.startswith(("has", "is")) else PLAIN
        elif owner == "Class" and name == "create":
            return Fn(EMPTY_FUNCTION, self.scope, EMPTY_SOURCE)
        elif owner == "Object" and name == "extendsObject" and len(args) > 1 and isinstance(args[1], Obj):
            if isinstance(args[0], Fn):
                args[1].proto = args[0].proto
                return args[1]
            self.unread(n, "the class it extends is not in the export")
            args[1].open = True
            return args[1]
        elif owner == "Object" and name in ("keys", "values") or owner == "Array" and name == "isArray":
            return PLAIN
        elif owner in ("String", "Math", "JSON", "Number", "Date") and name in SAFE_METHODS:
            return PLAIN
        self.unread(n, "this platform call is not read", f"{owner}.{name}")
        return UNKNOWN

    def call_element(self, e: Text, name: str, args: list, n: Node):
        part = e.alts[0][0] if len(e.alts) == 1 and len(e.alts[0]) == 1 else ("any",)
        known = part[0] == "ref"
        if name == "nil":
            if constants(e) is not None:
                return Bool(TRUE if single(e) == "" else FALSE if single(e) else MAYBE)
            return Bool(self.atom(part, "ISEMPTY", "") if known else MAYBE)
        if name == "changes":
            return Bool(self.atom(part, "CHANGES", "") if known and part[1] == "cur" else MAYBE)
        if name in ("changesTo", "changesFrom"):
            want = single(args[0]) if args else None
            op = "CHANGESTO" if name == "changesTo" else "CHANGESFROM"
            return Bool(self.atom(part, op, want) if known and part[1] == "cur" and want is not None else MAYBE)
        if name in ("toString", "getValue"):
            return replace(e, element=False)
        if name in ("setValue", "setDisplayValue") and known and len(part[2]) == 1:
            self.unread(n, "a field is set through its field object", name)
            return PLAIN
        if name == "getRefRecord":
            self.count += 1
            return Rec(str(self.count), PLAIN, tuple(self.path), exact=False)
        if name in SAFE_METHODS | {"getReferenceTable", "getName", "getTableName", "canRead", "canWrite", "hasValue",
                                   "getHTMLValue", "getGlideObject", "dateNumericValue"}:
            return PLAIN
        self.unread(n, "this field call is not read", name)
        return UNKNOWN

    # --- records
    def freeze(self, rec: Rec) -> Rec:
        """The record as it is at this point; what the script does to it later must not show in this step."""
        return replace(rec, query=list(rec.query), quiet=self.reached(rec.quiet),
                       sets={k: (v, self.reached(where)) for k, (v, where) in rec.sets.items()})

    def or_term(self, term: OrTerm, name: str, args: list, n: Node):
        rec = term.rec
        if name in ("addOrCondition", "addCondition") and term.index < len(rec.query):
            new = _condition(args)
            if new and name == "addOrCondition" and self.strong(rec.path) and rec.exact:
                rec.query[term.index] = rec.query[term.index] + [new]
            else:
                rec.query[term.index] = None  # fewer conditions select more records, never fewer
                rec.exact = False
            return term
        self.unread(n, "this query call is not read", name)
        return UNKNOWN

    def add_query(self, rec: Rec, term) -> OrTerm:
        if term is None or not self.strong(rec.path):
            rec.exact, term = False, None
        rec.query.append([term] if term else None)
        return OrTerm(rec, len(rec.query) - 1)

    def call_record(self, rec: Rec, name: str, args: list, n: Node, loop: bool):
        root = rec.root
        field_name = single(args[0]) if args else None
        if name in ("getValue", "getElement", "getDisplayValue") and args:
            if field_name is None:
                return PLAIN
            if name == "getDisplayValue":
                return PLAIN
            if root not in ("cur", "prev") and field_name in rec.sets:
                return self.now(rec.sets[field_name])
            return ref(root, field_name, element=name == "getElement")
        if name == "getUniqueValue":
            return ref(root, "sys_id")
        if name in ("getTableName", "getRecordClassName"):
            return replace(rec.table, element=False)
        if name == "setValue":
            if field_name is None:
                self.unread(n, "the field name is built at run time")
            else:
                self.set_field(rec, field_name, args[1] if len(args) > 1 else PLAIN, n)
            return PLAIN
        if name == "operation":
            return ref("cur", "__op")
        if name == "isNewRecord":
            return Bool(("atom", "__op", "=", "insert", "cur")) if root == "cur" else Bool(MAYBE)
        if name in RECORD_READS:
            return PLAIN
        if root == "prev":
            if name in ("update", "insert", "deleteRecord", "setAbortAction"):
                self.unread(n, "it writes through the previous version of the record", name)
            return PLAIN
        if name == "setAbortAction":
            if root == "cur" and args and isinstance(args[0], Bool) and args[0].tree == TRUE:
                self.step("abort", n)
            else:
                self.unread(n, "the script decides at run time whether the write is stopped")
            return PLAIN
        if name == "setWorkflow":
            off = bool(args) and isinstance(args[0], Bool) and args[0].tree == FALSE
            rec.quiet = tuple(self.path) if off else None
            return PLAIN
        if name in ("insert", "update", "deleteRecord", "updateMultiple", "deleteMultiple"):
            if name.endswith("Multiple"):
                self.step("query", n, rec=self.freeze(rec), loop=self.loop > 0, one=False)
            op = "insert" if name == "insert" else "delete" if name.startswith("delete") else "update"
            frozen = self.freeze(rec)
            frozen.each = rec.each or name.endswith("Multiple")
            self.step("write", n, rec=frozen, op=op, loop=self.loop > 0)
            return ref(root, "sys_id") if root == "cur" else PLAIN
        if root == "cur":
            self.unread(n, "it uses the current record to look for others", name)
            return UNKNOWN
        return self.search(rec, name, args, n, loop)

    def search(self, rec: Rec, name: str, args: list, n: Node, loop: bool):
        if name == "addQuery":
            if len(args) == 1:
                return self.add_query(rec, ("encoded", args[0]) if isinstance(args[0], Text) else None)
            return self.add_query(rec, _condition(args))
        if name == "addEncodedQuery":
            return self.add_query(rec, ("encoded", self.field_value(args[0])) if args else None)
        if name == "addActiveQuery":
            return self.add_query(rec, ("active", "=", const("true")))
        if name in ("addNullQuery", "addNotNullQuery") and args and single(args[0]):
            op = "ISEMPTY" if name == "addNullQuery" else "ISNOTEMPTY"
            return self.add_query(rec, (single(args[0]), op, const("")))
        if name in ("setLimit", "chooseWindow", "addJoinQuery", "addNullQuery", "addNotNullQuery"):
            rec.exact = False
            return PLAIN
        if name in ("query", "_query"):
            self.step("query", n, rec=self.freeze(rec), loop=self.loop > 0, one=False)
            rec.advanced, rec.query_loop, rec.each, rec.fresh = None, self.loop, False, False
            self._forget_sets(rec)
            return PLAIN
        if name == "get":
            term = (single(args[0]), "=", args[1]) if len(args) > 1 else ("sys_id", "=", args[0] if args else PLAIN)
            if term[0] is None or not isinstance(term[2], (Text, Bool)):
                term = None
            asked = self.freeze(rec)
            asked.query = [[term] if term else None]
            asked.exact = term is not None
            self.step("query", n, rec=asked, loop=self.loop > 0, one=True)
            rec.advanced, rec.query_loop, rec.each, rec.fresh = n.id, self.loop, False, False
            self._forget_sets(rec)
            return Bool(("rows", rec.root))
        if name in ("next", "_next", "hasNext"):
            if loop:
                known = rec.advanced is None or rec.advanced == n.id
                rec.each = True
            else:
                known = rec.advanced is None and self.loop == rec.query_loop
            if name != "hasNext":
                rec.advanced = n.id
                self._forget_sets(rec)
            return Bool(("rows", rec.root) if known else MAYBE)
        if name in ("initialize", "newRecord"):
            rec.fresh = self.strong(rec.path)
            self._forget_sets(rec)
            return PLAIN
        self.unread(n, "this record call is not read", name)
        return UNKNOWN

    def _forget_sets(self, rec: Rec) -> None:
        rec.sets = {k: (v, NEVER) for k, (v, where) in rec.sets.items() if not self.strong(where)}


RECORD_METHODS = {"addQuery", "addEncodedQuery", "addActiveQuery", "addNullQuery", "addNotNullQuery", "addJoinQuery",
                  "setLimit", "chooseWindow", "query", "_query", "get", "next", "_next", "hasNext", "initialize",
                  "newRecord", "insert", "update", "deleteRecord", "updateMultiple", "deleteMultiple", "setValue",
                  "setAbortAction", "setWorkflow", "operation", "isNewRecord", "applyTemplate", "insertWithReferences",
                  "updateWithReferences", "setForceUpdate", "applyEncodedQuery"}
ELEMENT_METHODS = {"nil", "changes", "changesTo", "changesFrom", "getRefRecord", "setValue", "setDisplayValue",
                   "getReferenceTable", "getName", "getTableName", "getHTMLValue", "getGlideObject", "hasValue",
                   "canRead", "canWrite", "dateNumericValue", "getJournalEntry", "getChoices", "setError"}
EMPTY_SOURCE = Source("", ["function () {}"], b"(function () {})")
EMPTY_FUNCTION = PARSER.parse(EMPTY_SOURCE.data).root_node.named_children[0].named_children[0].named_children[0]


def _condition(args: list):
    name = single(args[0]) if args else None
    if name is None or len(args) < 2:
        return None
    op, value = ("=", args[1]) if len(args) == 2 else (single(args[1]), args[2])
    if isinstance(value, Bool) and value.tree in (TRUE, FALSE):
        value = const("true" if value.tree == TRUE else "false")
    return (name, op, replace(value, element=False, null=False)) if op and isinstance(value, Text) else None


def _first_error(node: Node) -> Node:
    while True:
        child = next((c for c in node.children if c.has_error or c.is_error or c.is_missing), None)
        if child is None:
            return node
        node = child


def _leaves_loop(body: Node) -> set[str]:
    """Which of break, continue and return can end a pass of this loop early."""
    found, todo = set(), [body]
    while todo:
        n = todo.pop()
        if n.type in ("function_expression", "function_declaration", "arrow_function", "method_definition"):
            continue
        if n.type in ("return_statement", "break_statement", "continue_statement", "throw_statement"):
            found.add("return" if n.type in ("return_statement", "throw_statement") else "break")
        todo += n.named_children
    return found


def _unescape(raw: str) -> str:
    if "\\" not in raw:
        return raw
    out, i, simple = [], 0, {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0", "\n": ""}
    while i < len(raw):
        if raw[i] != "\\" or i + 1 >= len(raw):
            out.append(raw[i])
            i += 1
            continue
        c = raw[i + 1]
        size = 2 if c == "x" else 4 if c == "u" else 0
        digits = raw[i + 2:i + 2 + size]
        if size and len(digits) == size and all(d in "0123456789abcdefABCDEF" for d in digits):
            out.append(chr(int(digits, 16)))
            i += 2 + size
        else:
            out.append(simple.get(c, c))
            i += 2
    return "".join(out)
