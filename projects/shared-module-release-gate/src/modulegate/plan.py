"""Works out what `terraform plan` would do to one workspace when the module it calls changes.

Real inputs: the module source, the file that calls it, and the workspace's state. The move rules
follow Terraform's own; tests/golden holds the answers of the real binary for each of them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from . import hcl
from .evaluate import (
    UNKNOWN,
    Budget,
    Scope,
    TfError,
    TfSet,
    Unsupported,
    canonical,
    convert,
    equal,
    has_unknown,
    to_number,
    to_text,
)

CATALOGUE: dict[str, dict] = json.loads((Path(__file__).parent / "catalogue.json").read_text())["types"]
CATALOGUE["terraform_data"] = {
    "input": {"change": "update", "unset": "update", "default": None},
    "triggers_replace": {"change": "replace", "unset": "replace", "default": None},
}
CALL_META = {"source", "version", "count", "for_each", "providers", "depends_on"}
RESOURCE_META = {"count", "for_each", "provider", "depends_on"}
OTHER_ROOTS = {"each", "count", "self", "path", "terraform", "module"}
RESOURCE_META_BLOCKS = {"lifecycle", "provisioner", "connection", "timeouts"}
SECRET_WORDS = ("password", "secret_string", "secret_key", "private_key", "token", "user_data")
MAX_INSTANCES = 300
MAX_MOVES = 200
MAX_STATE = 2_000

Key = int | str | None


@dataclass(frozen=True)
class Address:
    type: str
    name: str
    key: Key = None

    @property
    def resource(self) -> tuple[str, str]:
        return self.type, self.name

    def __str__(self) -> str:
        key = "" if self.key is None else f"[{self.key}]" if isinstance(self.key, int) else f"[{json.dumps(self.key)}]"
        return f"{self.type}.{self.name}{key}"

    def sort_key(self):
        return self.type, self.name, isinstance(self.key, str), self.key if self.key is not None else -1


@dataclass(frozen=True)
class Move:
    source: Address
    target: Address
    from_root: bool = field(default=False, compare=False)

    @property
    def per_instance(self) -> bool:
        return self.source.key is not None or self.target.key is not None


@dataclass
class Instance:
    attributes: dict[str, Any]
    secret: set[str] = field(default_factory=set)
    tainted: bool = False


State = dict[Address, Instance]


class InputError(Exception):
    """The reader's own text cannot be read. The message says where."""


# ---- reading


class Module:
    def __init__(self, files: dict[str, str]):
        body = hcl.parse_files(files)
        self.blocks = body.blocks
        self.variables: dict[str, hcl.Block] = {}
        self.locals: dict[str, Any] = {}
        self.outputs: dict[str, hcl.Block] = {}
        self.resources: dict[tuple[str, str], hcl.Block] = {}
        self.data: dict[tuple[str, str], hcl.Block] = {}
        self.moved: list[Move] = []
        self.removed: dict[tuple[str, str], bool] = {}
        self.limits: list[str] = []
        for b in body.blocks:
            if b.kind == "resource" and len(b.labels) == 2:
                self._add(self.resources, (b.labels[0], b.labels[1]), b)
            elif b.kind == "data" and len(b.labels) == 2:
                self._add(self.data, (b.labels[0], b.labels[1]), b)
            elif b.kind in ("variable", "output") and len(b.labels) == 1:
                self._add(self.variables if b.kind == "variable" else self.outputs, b.labels[0], b)
            elif b.kind == "locals":
                self.locals.update(b.body.attrs)
            elif b.kind == "moved":
                self.moved.append(read_move(b, None))
            elif b.kind == "removed":
                address, _ = read_address(b, "from", None)
                keep = any(
                    x.body.attrs.get("destroy") == hcl.Lit(False) for x in b.body.all("lifecycle")
                )
                self.removed[address.resource] = keep
            elif b.kind == "module":
                self.limits.append(f"the module calls another module ({' '.join(b.labels)})")
            elif b.kind not in ("terraform", "provider", "check"):
                raise hcl.HclError(f"a {b.kind} block with these labels is not valid here", b.line, b.file)

    @staticmethod
    def _add(into: dict, key: Any, block: hcl.Block):
        if key in into:
            name = ".".join(key) if isinstance(key, tuple) else key
            raise hcl.HclError(f"{block.kind} {name} is declared twice", block.line, block.file)
        into[key] = block

    @cached_property
    def undeclared(self) -> list[TfError]:
        """References to names this module does not declare. Terraform refuses these before it plans anything."""
        loops = {n for b in self.blocks for n in _dynamic_names(b)}
        out = []
        for block in self.blocks:
            if block.kind not in ("resource", "data", "output", "locals", "module"):
                continue
            for node in _checked_expressions(block.body):
                for root, name in hcl.references(node):
                    if root in OTHER_ROOTS or root in loops:
                        continue
                    if root == "data":
                        kind, known, shown = "resource", tuple(name.split(".")) in self.data, f"data.{name}"
                    elif root == "var":
                        kind, known, shown = "input variable", name in self.variables, f"var.{name}"
                    elif root == "local":
                        kind, known, shown = "local value", name in self.locals, f"local.{name}"
                    else:
                        kind, known, shown = "resource", (root, name) in self.resources, f"{root}.{name}"
                    if not known:
                        what = " ".join([block.kind, *block.labels])
                        out.append(TfError(f"Reference to undeclared {kind}",
                                           f"{block.file} line {block.line}: {what} uses {shown}, "
                                           "which the module does not declare"))
        return out

    def settings(self, kind: str) -> list[hcl.Block]:
        return [b for b in self.blocks if b.kind == kind]

    def closure(self, node: Any) -> dict[tuple[str, str], Any]:
        """Everything an expression depends on inside the module, however far away."""
        found: dict[tuple[str, str], Any] = {}
        todo = [node]
        while todo:
            for n in hcl.walk(todo.pop()):
                if not (isinstance(n, hcl.Attr) and isinstance(n.of, (hcl.Var, hcl.Attr))):
                    continue
                if isinstance(n.of, hcl.Attr):
                    if n.of.of != hcl.Var("data"):
                        continue
                    ref = ("data", f"{n.of.name}.{n.name}")
                    target = self.data.get((n.of.name, n.name))
                else:
                    ref = (n.of.name, n.name)
                    target = (
                        self.locals.get(n.name) if n.of.name == "local"
                        else self.variables.get(n.name) if n.of.name == "var"
                        else self.resources.get(ref)
                    )
                if ref in found or target is None:
                    continue
                found[ref] = target
                todo += hcl.body_expressions(target.body) if isinstance(target, hcl.Block) else [target]
        return found


def _dynamic_names(block: hcl.Block):
    for b in block.body.blocks:
        if b.kind == "dynamic":
            yield from b.labels
            if isinstance(b.body.attrs.get("iterator"), hcl.Var):
                yield b.body.attrs["iterator"].name
        yield from _dynamic_names(b)


def _checked_expressions(body: hcl.Body):
    for name, node in body.attrs.items():
        if name not in ("provider", "providers", "ignore_changes"):
            yield node
    for block in body.blocks:
        yield from _checked_expressions(block.body)


def read_address(block: hcl.Block, attr: str, module: str | None) -> tuple[Address, bool]:
    """Returns the address and whether it is inside the called module."""

    def fail():
        raise hcl.HclError(f"{attr} must be a resource address", block.line, block.file)

    node = block.body.attrs.get(attr)
    steps: list[Any] = []
    while isinstance(node, (hcl.Attr, hcl.Index)):
        if isinstance(node, hcl.Index):
            if not isinstance(node.key, hcl.Lit):
                fail()
            steps.append([node.key.value])
        else:
            steps.append(node.name)
        node = node.of
    if not isinstance(node, hcl.Var):
        fail()
    steps.append(node.name)
    steps.reverse()
    inside = module is None
    if steps[0] == "module":
        if module is None or len(steps) < 4 or steps[1] != module or isinstance(steps[2], list) or steps[2] == "module":
            raise InputError(f"line {block.line}: a move of a whole module, or of a nested one, is not supported here")
        steps, inside = steps[2:], True
    if len(steps) not in (2, 3) or isinstance(steps[1], list) or (len(steps) == 3 and not isinstance(steps[2], list)):
        fail()
    return Address(steps[0], steps[1], steps[2][0] if len(steps) == 3 else None), inside


def read_move(block: hcl.Block, module: str | None) -> Move | None:
    source, source_inside = read_address(block, "from", module)
    target, target_inside = read_address(block, "to", module)
    if module is not None and source_inside != target_inside:
        raise InputError(f"line {block.line}: a move into or out of the module is not supported here")
    return Move(source, target, module is not None) if source_inside else None


class Root:
    """The workspace file that calls the module."""

    def __init__(self, text: str):
        body = hcl.parse_files({"main.tf": text})
        calls = body.all("module")
        if len(calls) != 1:
            raise InputError(f"the workspace file must have exactly one module block, this one has {len(calls)}")
        call = calls[0]
        self.name: str = call.labels[0] if call.labels else ""
        self.inputs = {k: v for k, v in call.body.attrs.items() if k not in CALL_META}
        if "count" in call.body.attrs or "for_each" in call.body.attrs:
            raise InputError("a module block with count or for_each is not supported here")
        self.source = self._text(call, "source")
        self.version = self._text(call, "version")
        self.moved = [m for b in body.all("moved") if (m := read_move(b, self.name))]
        self.used_outputs: set[str] = set()
        self._variables = {b.labels[0]: b for b in body.all("variable") if b.labels}
        self._locals = {k: v for b in body.all("locals") for k, v in b.body.attrs.items()}
        for block in body.blocks:
            if block.kind in ("moved", "removed", "import"):
                continue
            for expression in hcl.body_expressions(block.body):
                for node in hcl.walk(expression):
                    if isinstance(node, hcl.Attr) and node.of == hcl.Attr(hcl.Var("module"), self.name):
                        self.used_outputs.add(node.name)

    @staticmethod
    def _text(call: hcl.Block, name: str) -> str | None:
        node = call.body.attrs.get(name)
        if node is None:
            return None
        if not isinstance(node, hcl.Lit) or not isinstance(node.value, str):
            raise InputError(f"{name} of the module block must be a plain string")
        return node.value

    def scope(self, budget: Budget) -> Scope:
        def lookup(root: str):
            if root == "var":
                return Lazy(lambda n: self._variable(n, scope))
            if root == "local":
                return Lazy(lambda n: scope.run(self._locals[n]) if n in self._locals else _missing("local", n))
            raise Unsupported(f"{root} in the workspace file")

        scope = Scope(lookup, budget)
        return scope

    def _variable(self, name: str, scope: Scope):
        block = self._variables.get(name)
        if block is None or "default" not in block.body.attrs:
            raise Unsupported(f"var.{name} of the workspace, whose value is not in the file")
        return convert(scope.run(block.body.attrs["default"]), block.body.attrs.get("type"), f"var.{name}")


def _missing(kind: str, name: str):
    raise TfError("Reference to undeclared " + kind, f"{kind}.{name} is not declared")


class Lazy:
    """An object whose members are worked out the first time they are read."""

    def __init__(self, get):
        self.get, self.seen, self.busy = get, {}, set()

    def member(self, name: str):
        if name not in self.seen:
            if name in self.busy:
                raise TfError("Cycle", f"{name} depends on itself")
            self.busy.add(name)
            try:
                self.seen[name] = self.get(name)
            finally:
                self.busy.discard(name)
        return self.seen[name]


def read_state(text: str, module: str) -> State:
    """Reads `terraform state pull` or `terraform show -json` output and keeps what the module owns."""
    try:
        raw = json.loads(text)
    except (ValueError, RecursionError) as e:
        raise InputError(f"the state is not valid JSON: {e}") from None
    if not isinstance(raw, dict):
        raise InputError("the state must be a JSON object")
    wanted = f"module.{module}"
    out: State = {}
    others: set[str] = set()
    try:
        if "values" in raw:
            rows = list(_show_rows(raw["values"].get("root_module", {})))
        elif "resources" in raw:
            rows = list(_state_rows(raw))
        else:
            raise InputError("the state has no resources: paste `terraform state pull` or `terraform show -json`")
        for owner, rtype, name, key, attributes, secret, tainted in rows:
            if owner == wanted:
                if key is not None and not isinstance(key, (int, str)) or not isinstance(attributes, dict):
                    raise InputError("the state is not in a shape Terraform writes")
                out[Address(str(rtype), str(name), key)] = Instance(attributes, secret, tainted)
            else:
                others.add(owner or "the root module")
                if owner.startswith(wanted + "."):
                    raise InputError(f"{owner} is a module inside the module, which is not supported here")
    except (AttributeError, KeyError, TypeError, IndexError):
        raise InputError("the state is not in a shape Terraform writes") from None
    if len(out) > MAX_STATE:
        raise InputError(f"the state has more than {MAX_STATE} objects in this module")
    if not out and others:
        raise InputError(f"the state has nothing in {wanted}, only in {', '.join(sorted(others)[:3])}")
    return out


def _state_rows(raw: dict):
    for r in raw["resources"]:
        if r.get("mode", "managed") != "managed":
            continue
        for i in r["instances"]:
            if "deposed" in i:
                continue
            attributes = i["attributes"]
            if r["type"] == "terraform_data":
                attributes = {k: v["value"] if isinstance(v, dict) and set(v) == {"value", "type"} else v
                              for k, v in attributes.items()}
            secret = {path[0]["value"] for path in i.get("sensitive_attributes", []) if path}
            yield (r.get("module", ""), r["type"], r["name"], i.get("index_key"), attributes, secret,
                   i.get("status") == "tainted")


def _show_rows(module: dict):
    for r in module.get("resources", []):
        if r.get("mode", "managed") == "managed":
            secret = {k for k, v in r.get("sensitive_values", {}).items() if v is True}
            yield (module.get("address", ""), r["type"], r["name"], r.get("index"), r["values"], secret,
                   bool(r.get("tainted")))
    for child in module.get("child_modules", []):
        yield from _show_rows(child)


# ---- moves


def check_moves(moves: list[Move]) -> list[Move]:
    """Terraform's own rules for a set of moved blocks. Returns them in the order they run."""
    # `a` as a whole resource and `a` as the one instance without a key are different ends of a move.
    by_source: dict[tuple[bool, Address], Move] = {}
    by_target: dict[tuple[bool, Address], Move] = {}
    unique: list[Move] = []
    if len(moves) > MAX_MOVES:
        raise Unsupported(f"more than {MAX_MOVES} moved blocks")
    for m in moves:
        if m in unique:
            continue
        source, target = (m.per_instance, m.source), (m.per_instance, m.target)
        if source in by_source:
            raise TfError("Ambiguous move statements",
                          f"{m.source} is moved to {by_source[source].target} and to {m.target}")
        if target in by_target:
            raise TfError("Ambiguous move statements",
                          f"{by_target[target].source} and {m.source} are both moved to {m.target}")
        if m.source.type != m.target.type:
            raise Unsupported(f"a move from {m.source.type} to {m.target.type}, which only some providers allow")
        by_source[source] = by_target[target] = m
        unique.append(m)

    def feeds(a: Move, b: Move) -> bool:
        if a.per_instance and b.per_instance:
            return a.target == b.source
        # An instance that has its own statement leaves before the rest of its resource moves.
        if a.per_instance and not b.per_instance and a.source.resource == b.source.resource:
            return True
        # An instance only lands in a resource after that resource has arrived as a whole.
        if b.per_instance and not a.per_instance and a.target.resource == b.target.resource:
            return True
        return a.target.resource == b.source.resource

    waits_for = {m: {o for o in unique if o is not m and feeds(o, m)} for m in unique}
    order: list[Move] = []
    while waits_for:
        ready = [m for m, before in waits_for.items() if not before]
        if not ready:
            raise TfError("Cyclic dependency in move statements", " and ".join(str(m.source) for m in waits_for))
        order += ready
        for m in ready:
            del waits_for[m]
        for before in waits_for.values():
            before.difference_update(ready)
    return order


def implied_moves(module: Module, state: State, explicit: list[Move]) -> list[Move]:
    """Adding or dropping `count` keeps the object, unless a moved block already names the resource."""
    named = {a.resource for m in explicit for a in (m.source, m.target)}
    out = []
    for address in state:
        block = module.resources.get(address.resource)
        if block is None or address.resource in named:
            continue
        zero, plain = Address(*address.resource, 0), Address(*address.resource)
        if address.key is None and "count" in block.body.attrs and zero not in state:
            out.append(Move(plain, zero))
        elif address == zero and not {"count", "for_each"} & block.body.attrs.keys() and plain not in state:
            out.append(Move(zero, plain))
    return out


def apply_moves(state: State, moves: list[Move]) -> tuple[State, dict[Address, Address], list[Move]]:
    """Returns the state under its new addresses, where each object was, and the moves that were refused."""
    out, was, refused = dict(state), {a: a for a in state}, []
    for m in moves:
        # A whole resource only moves to a name that holds nothing yet, not even another instance.
        taken = not m.per_instance and any(a.resource == m.target.resource for a in out)
        for address in sorted(out, key=Address.sort_key):
            if m.per_instance:
                if address != m.source:
                    continue
                target = m.target
            elif address.resource == m.source.resource:
                target = Address(*m.target.resource, address.key)
            else:
                continue
            if taken or target in out:
                refused.append(Move(address, target))
                continue
            out[target], was[target] = out.pop(address), was.pop(address)
    return out, {k: v for k, v in was.items() if k != v}, refused


# ---- the plan


@dataclass
class AttrChange:
    name: str
    before: Any
    after: Any
    effect: str  # update, replace, unknown
    why: str = ""


@dataclass
class Change:
    address: Address
    action: str  # no-op, update, replace, delete, create, forget, unknown
    was: Address | None = None
    attrs: list[AttrChange] = field(default_factory=list)
    before: Instance | None = None
    config: dict[str, Any] = field(default_factory=dict)
    why: str = ""


@dataclass
class Plan:
    changes: list[Change] = field(default_factory=list)
    errors: list[TfError] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)
    refused: list[Move] = field(default_factory=list)
    root_moves_used: int = 0

    def count(self, *actions: str) -> int:
        return sum(c.action in actions for c in self.changes)


class InstanceRef:
    def __init__(self, planner: Planner, address: Address):
        self.planner, self.address = planner, address

    def member(self, name: str):
        return self.planner.planned_value(self.address, name)


class Planner:
    def __init__(self, module: Module, previous: Module, root: Root, state: State):
        self.module, self.previous, self.root = module, previous, root
        self.before = state
        self.budget = Budget()
        self.keys: dict[tuple[str, str], list[tuple[Key, Any]]] = {}
        self.done: dict[Address, Change] = {}
        self.busy: set[Address] = set()
        self.result = Plan()
        self.scope = Scope(self._lookup, self.budget)
        self.variables = Lazy(self._variable)
        self.locals = Lazy(self._local)

    # names

    def _lookup(self, name: str):
        if name == "var":
            return self.variables
        if name == "local":
            return self.locals
        if name in ("data", "path", "terraform", "module", "self"):
            raise Unsupported(f"a value from {name}")
        if any(t == name for t, _ in self.module.resources):
            return Lazy(lambda n: self._resource((name, n)))
        if name in ("each", "count"):
            raise TfError("Reference to " + name, f"{name} can only be used in a resource that repeats")
        raise TfError("Reference to undeclared resource", f"{name} is not declared in the module")

    def _variable(self, name: str):
        block = self.module.variables.get(name)
        if block is None:
            _missing("input variable", name)
        attrs = block.body.attrs
        value = self.root.scope(self.budget).run(self.root.inputs[name]) if name in self.root.inputs else None
        if name not in self.root.inputs or (value is None and attrs.get("nullable") == hcl.Lit(False)):
            if "default" not in attrs:
                raise TfError("Missing required argument", f'the module needs "{name}"')
            value = Scope(budget=self.budget).run(attrs["default"])
        return convert(value, attrs.get("type"), f"var.{name}")

    def _local(self, name: str):
        if name not in self.module.locals:
            _missing("local value", name)
        return self.scope.run(self.module.locals[name])

    def _resource(self, resource: tuple[str, str]):
        block = self.module.resources.get(resource)
        if block is None:
            _missing("resource", ".".join(resource))
        refs = {key: InstanceRef(self, Address(*resource, key)) for key, _ in self.expand(resource)}
        if "count" in block.body.attrs:
            return list(refs.values())
        return refs if "for_each" in block.body.attrs else refs[None]

    def expand(self, resource: tuple[str, str]) -> list[tuple[Key, Any]]:
        if resource not in self.keys:
            found = self._expand(self.module.resources[resource], ".".join(resource))
            if sum(map(len, self.keys.values())) + len(found) > MAX_INSTANCES:
                raise Unsupported(f"more than {MAX_INSTANCES} instances in one module")
            self.keys[resource] = found
        return self.keys[resource]

    def _expand(self, block: hcl.Block, name: str) -> list[tuple[Key, Any]]:
        attrs = block.body.attrs
        if "count" in attrs:
            n = self.scope.run(attrs["count"])
            if n is UNKNOWN or n is None or not isinstance(to_number(n), int) or to_number(n) < 0:
                raise TfError("Invalid count argument", f"count of {name} must be a whole number known before apply")
            if to_number(n) > MAX_INSTANCES:
                raise Unsupported(f"more than {MAX_INSTANCES} instances in one module")
            return [(i, None) for i in range(to_number(n))]
        if "for_each" in attrs:
            each = self.scope.run(attrs["for_each"])
            if isinstance(each, TfSet) and all(isinstance(v, str) for v in each):
                pairs = [(v, v) for v in each]
            elif isinstance(each, dict):
                pairs = [(k, each[k]) for k in sorted(each)]
            else:
                raise TfError("Invalid for_each argument", f"for_each of {name} must be a map or a set of strings")
            return pairs
        return [(None, None)]

    # steps

    def run(self) -> Plan:
        result = self.result
        result.unknown += self.module.limits
        result.errors += self.module.undeclared
        if result.errors:
            return result
        for kind in ("terraform", "provider"):
            if self.module.settings(kind) != self.previous.settings(kind):
                result.unknown.append(f"a changed {kind} block in the module")
        self._guard(self._check_call)
        for name in self.module.variables:
            self._guard(lambda n=name: self._check_variable(n))
        for resource in self.module.resources:
            self._guard(lambda r=resource: self.expand(r))
        if result.errors:
            return result
        explicit = self.module.moved + self.root.moved
        try:
            self._check_still_declared(explicit)
            self._check_removed()
            if result.errors:
                return result
            order = check_moves(explicit + implied_moves(self.module, self.before, explicit))
        except TfError as e:
            result.errors.append(e)
            return result
        except Unsupported as e:
            result.unknown.append(str(e))
            order = []
        self.state, self.was, result.refused = apply_moves(self.before, order)
        for m in self.root.moved:
            result.root_moves_used += any(
                a == m.source if m.per_instance else a.resource == m.source.resource for a in self.before)
        for resource in self.module.resources:
            for key, _ in self.keys.get(resource, []):
                self._guard(lambda a=Address(*resource, key): self.change(a))
        for address in self.state:
            if address not in self.done:
                self._guard(lambda a=address: self._leftover(a))
        for resource, block in self.module.resources.items():
            for key, _ in self.keys.get(resource, []):
                self._guard(lambda b=block, a=Address(*resource, key): self._check_conditions(b, a))
        for name, block in self.module.outputs.items():
            self._guard(lambda n=name, b=block: self._check_output(n, b))
        result.changes = sorted(self.done.values(), key=lambda c: c.address.sort_key())
        if result.errors:
            result.changes = []
        return result

    def _guard(self, step):
        try:
            step()
        except TfError as e:
            if str(e) not in [str(x) for x in self.result.errors]:
                self.result.errors.append(e)
        except Unsupported as e:
            if str(e) not in self.result.unknown:
                self.result.unknown.append(str(e))

    def _check_call(self):
        for name in self.root.inputs:
            if name not in self.module.variables:
                self.result.errors.append(TfError("Unsupported argument", f'the module has no input "{name}"'))
        for name in sorted(self.root.used_outputs - self.module.outputs.keys()):
            self.result.errors.append(TfError("Unsupported attribute", f'the module has no output "{name}"'))

    def _untouched(self, body: hcl.Body, old: hcl.Body | None) -> bool:
        """True when these lines, and everything they depend on, are the same in both versions."""
        return body == old and all(
            self.module.closure(n) == self.previous.closure(n) for n in hcl.body_expressions(body))

    def _check_conditions(self, block: hcl.Block, address: Address):
        origin = self._origin(address)
        for life in block.body.all("lifecycle"):
            for rule in life.body.blocks:
                if rule.kind not in ("precondition", "postcondition"):
                    continue
                if origin and any(self._untouched(rule.body, r.body) for x in origin.body.all("lifecycle")
                                  for r in x.body.all(rule.kind)):
                    continue
                self._condition(rule, self._instance_scope(address), str(address))

    def _check_output(self, name: str, block: hcl.Block):
        old = self.previous.outputs.get(name)
        if self._untouched(block.body, old.body if old else None):
            return
        self.scope.run(block.body.attrs.get("value", hcl.Lit(None)))
        for rule in block.body.all("precondition"):
            self._condition(rule, self.scope, f"output {name}")

    def _condition(self, rule: hcl.Block, scope: Scope, where: str):
        holds = scope.run(rule.body.attrs.get("condition", hcl.Lit(None)))
        if holds is UNKNOWN:
            raise Unsupported(f"the {rule.kind} of {where} before the apply")
        if holds is not True:
            what = "Module output value" if where.startswith("output ") else "Resource"
            raise TfError(f"{what} {rule.kind} failed", f"the {rule.kind} of {where} does not hold")

    def _check_variable(self, name: str):
        self.variables.member(name)
        old = self.previous.variables.get(name)
        for rule in self.module.variables[name].body.all("validation"):
            if old and rule in old.body.all("validation"):
                continue  # the same rule already accepts this workspace's value
            if self.scope.run(rule.body.attrs.get("condition", hcl.Lit(True))) is not True:
                message = rule.body.attrs.get("error_message")
                raise TfError("Invalid value for variable",
                              f"var.{name}: {self.scope.run(message) if message else 'the rule refuses it'}")

    def _check_still_declared(self, moves: list[Move]):
        for m in moves:
            if m.source == m.target:
                self.result.errors.append(TfError("Redundant move statement", f"{m.source} is moved to itself"))
                continue
            if m.source.resource not in self.module.resources:
                continue
            if not m.per_instance or m.source.key in [k for k, _ in self.keys.get(m.source.resource, [])]:
                self.result.errors.append(TfError(
                    "Moved object still exists",
                    f"{m.source} is moved to {m.target}, but this version of the module still declares it"))

    def _check_removed(self):
        for resource in self.module.removed:
            if resource in self.module.resources:
                raise TfError("Removed resource still exists", f"{'.'.join(resource)} is removed and still declared")

    def _leftover(self, address: Address):
        change = Change(address, "delete", self.was.get(address), before=self.state[address])
        block = self.module.resources.get(address.resource)
        if block is not None:
            if address.resource not in self.keys:
                change.action = "unknown"
                change.why = "the tool cannot work out how many of these the module declares"
            else:
                if self._protected(block):
                    raise TfError("Instance cannot be destroyed", f"{address} has prevent_destroy")
                have = [Address(*address.resource, k) for k, _ in self.keys[address.resource]]
                change.why = "the module now declares " + (
                    ", ".join(str(a) for a in have[:3]) if have else "none of these") + ", not this address"
        elif self.module.removed.get(address.resource):
            change.action, change.why = "forget", "a removed block drops it from state and leaves it running"
        else:
            change.why = f"{'.'.join(address.resource)} is no longer in the module"
        self.done[address] = change

    @staticmethod
    def _protected(block: hcl.Block) -> bool:
        return any(b.body.attrs.get("prevent_destroy") == hcl.Lit(True) for b in block.body.all("lifecycle"))

    # one instance

    def change(self, address: Address) -> Change:
        if address in self.done:
            return self.done[address]
        if address in self.busy:
            raise TfError("Cycle", f"{address} depends on itself")
        self.busy.add(address)
        try:
            change = self._change(address)
        finally:
            self.busy.discard(address)
        self.done[address] = change
        if change.action == "replace" and self._protected(self.module.resources[address.resource]):
            raise TfError("Instance cannot be destroyed", f"{address} must be replaced, and it has prevent_destroy")
        return change

    def _instance_scope(self, address: Address) -> Scope:
        value = dict(self.expand(address.resource))[address.key]
        if isinstance(address.key, int):
            return self.scope.child({"count": {"index": address.key}})
        if isinstance(address.key, str):
            return self.scope.child({"each": {"key": address.key, "value": value}})
        return self.scope

    def _change(self, address: Address) -> Change:
        block = self.module.resources[address.resource]
        scope = self._instance_scope(address)
        nodes = {k: v for k, v in block.body.attrs.items() if k not in RESOURCE_META}
        for b in block.body.blocks:
            if b.kind not in RESOURCE_META_BLOCKS:
                nodes.setdefault(b.kind, []).append(b)
        before = self.state.get(address)
        change = Change(address, "create", self.was.get(address), before=before)
        problems: dict[str, str] = {}
        for name, node in nodes.items():
            try:
                change.config[name] = self._value(node, scope)
            except Unsupported as e:
                problems[name] = str(e)
        origin = self._origin(address)
        elsewhere = block.body.attrs.get("provider") != (origin.body.attrs.get("provider") if origin else None)
        if before is None:
            change.why = "nothing in state at this address"
            if elsewhere:
                raise Unsupported(f"the provider that {address} names")
            return change
        ignored, partly, trigger = self._lifecycle(block)
        rules = CATALOGUE.get(address.type)
        for name, node in nodes.items():
            if name in ignored or ignored == {"all"}:
                continue
            old = before.attributes.get(name)
            secret = name in before.secret or any(w in name for w in SECRET_WORDS) or self._from_secret(node)
            effect = (rules or {}).get(name, {}).get("change", "unknown")
            if name in problems:
                if not self._same_as_before(address, name, node):
                    change.attrs.append(AttrChange(name, "(sensitive)" if secret else old, None, "unknown",
                                                   f"it uses {problems[name]}"))
                continue
            new = change.config[name]
            if name not in before.attributes and not _empty(new):
                change.attrs.append(AttrChange(name, None, new, "unknown", "the state has no value for it"))
            elif not same_value(new, old, strict=address.type == "terraform_data"):
                why = "" if effect != "unknown" else "whether this forces a replacement is not recorded here"
                if name in partly:
                    effect, why = "unknown", "ignore_changes covers part of it"
                change.attrs.append(AttrChange(name, *(("(sensitive)",) * 2 if secret else (old, new)), effect, why))
        # The provider also puts back the default of an attribute that neither version sets.
        defaults = [n for n, rule in (rules or {}).items() if "default" in rule and n not in nodes]
        for name in dict.fromkeys(self._dropped(address, nodes) + defaults):
            old = before.attributes.get(name)
            rule = (rules or {}).get(name, {"unset": "unknown"})
            nothing = old is None if address.type == "terraform_data" else _empty(old)
            if name in ignored or rule.get("unset", "unknown") == "keep" or nothing:
                continue
            if "default" in rule and same_value(rule["default"], old, strict=address.type == "terraform_data"):
                continue
            hidden = name in before.secret or any(w in name for w in SECRET_WORDS)
            change.attrs.append(AttrChange(
                name, "(sensitive)" if hidden else old, rule.get("default"), rule.get("unset", "unknown"),
                "the module does not set it"))
        if elsewhere:
            change.attrs.append(AttrChange("provider", None, None, "unknown",
                                           "it names another provider configuration, perhaps another region or account"))
        if trigger:
            change.attrs.append(AttrChange("lifecycle", None, None, "unknown", "it uses replace_triggered_by"))
        effects = {a.effect for a in change.attrs}
        change.action = next((e for e in ("replace", "unknown", "update") if e in effects), "no-op")
        if before.tainted:
            change.action, change.why = "replace", "it is marked as tainted in state"
        return change

    def _value(self, node: Any, scope: Scope) -> Any:
        if not isinstance(node, list):
            return scope.run(node)
        return [self._block_value(b, scope) for b in node]

    def _block_value(self, block: hcl.Block, scope: Scope) -> dict:
        if block.kind == "dynamic":
            raise Unsupported("a dynamic block")
        out = {k: scope.run(v) for k, v in block.body.attrs.items()}
        for b in block.body.blocks:
            out.setdefault(b.kind, []).append(self._block_value(b, scope))
        return out

    @staticmethod
    def _lifecycle(block: hcl.Block) -> tuple[set[str], set[str], bool]:
        ignored, partly, trigger = set(), set(), False
        for b in block.body.all("lifecycle"):
            node = b.body.attrs.get("ignore_changes")
            if node == hcl.Var("all"):
                ignored.add("all")
            elif isinstance(node, hcl.ListOf):
                for item in node.items:
                    if isinstance(item, hcl.Var):
                        ignored.add(item.name)
                    elif isinstance(item, (hcl.Attr, hcl.Index)) and isinstance(item.of, hcl.Var):
                        partly.add(item.of.name)
            trigger = trigger or "replace_triggered_by" in b.body.attrs
        return ignored, partly, trigger

    def _origin(self, address: Address) -> hcl.Block | None:
        return self.previous.resources.get(self.was.get(address, address).resource)

    def _dropped(self, address: Address, nodes: dict) -> list[str]:
        """Attributes the current module sets on this object and the candidate does not."""
        old = self._origin(address)
        if old is None:
            return []
        names = [k for k in old.body.attrs if k not in RESOURCE_META]
        names += [b.kind for b in old.body.blocks if b.kind not in RESOURCE_META_BLOCKS]
        return [n for n in dict.fromkeys(names) if n not in nodes]

    def _from_secret(self, node: Any) -> bool:
        parts = [e for b in node for e in hcl.body_expressions(b.body)] if isinstance(node, list) else [node]
        return any(
            ref[0] == "var" and target.body.attrs.get("sensitive") == hcl.Lit(True)
            for p in parts for ref, target in self.module.closure(p).items())

    def _same_as_before(self, address: Address, name: str, node: Any) -> bool:
        """True when a value this tool cannot compute is still certain not to change with this release."""
        old = self._origin(address)
        if old is None or isinstance(node, list) or old.body.attrs.get(name) != node:
            return False
        closure = self.module.closure(node)
        if closure != self.previous.closure(node):
            return False
        for n in hcl.walk(node):
            if n in (hcl.Var("each"), hcl.Var("count")) and address in self.was:
                return False
        for ref in closure:
            if ref in self.module.resources:
                for key, _ in self.expand(ref):
                    if self.change(Address(*ref, key)).action not in ("no-op", "update"):
                        return False
        return True

    def planned_value(self, address: Address, name: str) -> Any:
        change = self.change(address)
        if name in change.config:
            return change.config[name]
        block = self.module.resources[address.resource]
        if name in block.body.attrs:
            raise Unsupported(f"{address}.{name}, which this tool cannot work out")
        if change.action in ("create", "replace"):
            return UNKNOWN
        if change.action == "unknown":
            raise Unsupported(f"{address}.{name}, which may change")
        if address.type == "terraform_data" and name == "output" and change.action == "update":
            return UNKNOWN
        if change.before is None or name not in change.before.attributes:
            raise Unsupported(f"{address}.{name}, which is not in the state")
        return change.before.attributes[name]


def _empty(value: Any) -> bool:
    return value is None or (value is not UNKNOWN and value in ("", 0, False, [], {}))


def same_value(new: Any, old: Any, strict: bool = False) -> bool:
    """Compares a configured value with one from state, which may be typed or ordered differently."""
    if has_unknown(new) or has_unknown(old):
        return False
    if strict:
        return equal(new, old)
    if _empty(new) and _empty(old):
        return True
    if isinstance(new, dict) and isinstance(old, dict):
        # A nested block in state also lists every field the module leaves out.
        return all(same_value(new.get(k), old.get(k)) for k in new.keys() | old.keys())
    if isinstance(new, list) and isinstance(old, list):
        if len(new) != len(old):
            return False
        if any(isinstance(v, (dict, list)) for v in new):
            left = list(old)
            for v in new:
                match = next((i for i, o in enumerate(left) if same_value(v, o)), None)
                if match is None:
                    return False
                left.pop(match)
            return True
        return sorted(map(_plain, new)) == sorted(map(_plain, old))
    if isinstance(new, (dict, list)) or isinstance(old, (dict, list)):
        return False
    return _plain(new) == _plain(old)


def _plain(value: Any) -> str:
    return canonical(value) if value is None or isinstance(value, (dict, list)) else to_text(value)


def plan(module: Module, previous: Module, root: Root, state: State) -> Plan:
    try:
        return Planner(module, previous, root, state).run()
    except RecursionError:
        return Plan(unknown=["code nested this deeply"])

