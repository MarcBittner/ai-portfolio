"""Reads `terraform show -json` output: what each resource is before and after, and what must come first."""

from dataclasses import dataclass, field

MAX_RESOURCES = 3000


class InputError(ValueError):
    """The reader's input cannot be used, with a message meant for them."""


@dataclass
class Resource:
    id: str
    workspace: str
    address: str
    type: str
    action: str = "none"  # none, create, update, delete, replace
    create_first: bool = False
    before: dict | None = None
    after: dict | None = None
    unknown: dict = field(default_factory=dict)
    written: dict | None = None  # the configuration's expressions
    module: str = ""
    index: object = None
    old_needs: set = field(default_factory=set)
    needs: set = field(default_factory=set)

    @property
    def changed(self):
        return self.action != "none"


ACTIONS = {
    ("no-op",): "none", ("read",): "none", ("create",): "create", ("update",): "update", ("delete",): "delete",
    ("delete", "create"): "replace", ("create", "delete"): "replace", ("forget",): "none",
}  # fmt: skip


def _dict(value, what):
    if not isinstance(value, dict):
        raise InputError(f"{what} is not a JSON object. Paste the output of: terraform show -json plan.out")
    return value


def _modules(config, path=""):
    """Every module in the configuration, keyed by its path without instance keys."""
    yield path, config
    for name, call in (config.get("module_calls") or {}).items():
        yield from _modules(call.get("module") or {}, f"{path}module.{name}.")


def _plain(address):
    """`module.a["x"].aws_vpc.b[0]` as the configuration spells it: `module.a.aws_vpc.b`."""
    out, depth = [], 0
    for ch in address:
        depth += ch == "["
        if not depth:
            out.append(ch)
        depth -= ch == "]"
    return "".join(out)


def _state_resources(module):
    yield from module.get("resources") or []
    for child in module.get("child_modules") or []:
        yield from _state_resources(child)


class Plan:
    def __init__(self, name, doc):
        doc = _dict(doc, f"The {name} plan")
        if "resource_changes" not in doc or "configuration" not in doc:
            raise InputError(f"The {name} file is not a plan: it has no resource_changes or no configuration. Use: terraform show -json plan.out")
        if doc.get("errored"):
            raise InputError(f"Terraform marked the {name} plan as errored, so it is incomplete. Plan again first.")
        self.name = name
        self.resources = {}
        try:
            self._read(doc)
        except (AttributeError, KeyError, TypeError) as err:
            raise InputError(f"The {name} plan does not have the shape Terraform writes ({type(err).__name__}: {err}).") from err

    def _read(self, doc):
        self.modules = dict(_modules(doc["configuration"].get("root_module") or {}))
        written = {}
        for path, module in self.modules.items():
            for r in module.get("resources") or []:
                written[path + r["address"]] = (path, r)
        if len(doc["resource_changes"]) > MAX_RESOURCES:
            raise InputError(f"The {self.name} plan has more than {MAX_RESOURCES} resources.")
        for rc in doc["resource_changes"]:
            if rc.get("mode") != "managed":
                continue
            change = rc["change"]
            action = ACTIONS.get(tuple(change["actions"]))
            if action is None:
                raise InputError(f"{rc['address']} has an action this tool does not know: {change['actions']}")
            path, conf = written.get(_plain(rc["address"]), ("", None))
            expressions = None
            if conf:
                expressions = dict(conf.get("expressions") or {})
                expressions["depends_on"] = {"references": conf.get("depends_on") or []}
            self.resources[rc["address"]] = Resource(
                id=f"{self.name}:{rc['address']}", workspace=self.name, address=rc["address"], type=rc["type"], action=action,
                create_first=change["actions"] == ["create", "delete"], before=change.get("before"), after=change.get("after"),
                unknown=change.get("after_unknown") or {}, written=expressions, module=path, index=rc.get("index"),
            )  # fmt: skip
        by_plain = {}
        for address in self.resources:
            by_plain.setdefault(_plain(address), []).append(address)
        self.by_plain = by_plain
        prior = ((doc.get("prior_state") or {}).get("values") or {}).get("root_module") or {}
        for r in _state_resources(prior):
            if r["address"] in self.resources:
                self.resources[r["address"]].old_needs = {a for d in r.get("depends_on") or [] for a in by_plain.get(_plain(d), [])}
        self._order()

    def _order(self):
        direct = {a: self._all_refs(r) for a, r in self.resources.items()}
        for address, r in self.resources.items():
            if r.action in ("create", "update", "replace"):
                seen, stack = set(), [address]
                while stack:
                    for nxt in direct[stack.pop()] - seen:
                        seen.add(nxt)
                        stack.append(nxt)
                r.needs |= {a for a in seen - {address} if self.resources[a].action in ("create", "update", "replace")}
        for address, r in self.resources.items():
            if not r.changed:
                continue
            # A thing is removed only after everything that leaned on it has been changed or removed.
            for old in r.old_needs:
                if self.resources[old].action == "delete" and old != address:
                    self.resources[old].needs.add(address)

    def _all_refs(self, r):
        found = set()

        def walk(node):
            if isinstance(node, dict):
                if isinstance(node.get("references"), list):
                    found.update(a for a, _ in self.follow(node["references"], r))
                for k, v in node.items():
                    if k != "references":
                        walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(r.written or {})
        return found

    def follow(self, references, r, module=None, depth=0):
        """The (address, attribute) pairs that references lead to, through variables and module outputs."""
        path = r.module if module is None else module
        # Terraform lists `a.b.id` and then `a.b`: the longest one says which attribute is used.
        longest = [x for x in references if not any(y != x and y.startswith(x + ".") for y in references)]
        for ref in longest if depth < 12 else []:
            parts = _plain(ref).split(".")
            if parts[0] == "var" and path:
                parent, name = path.rstrip(".").rsplit("module.", 1)
                call = (self.modules[parent].get("module_calls") or {}).get(name, {})
                expr = (call.get("expressions") or {}).get(parts[1]) or {}
                yield from self.follow(expr.get("references") or [], r, parent, depth + 1)
            elif parts[0] == "module" and len(parts) > 2:
                child = f"{path}module.{parts[1]}."
                out = (self.modules.get(child, {}).get("outputs") or {}).get(parts[2]) or {}
                yield from self.follow((out.get("expression") or {}).get("references") or [], r, child, depth + 1)
            elif len(parts) >= 2:
                hits = self.by_plain.get(path + ".".join(parts[:2]), [])
                same = [a for a in hits if self.resources[a].index == r.index]
                for a in same if len(hits) > 1 and same else hits:
                    yield a, parts[2] if len(parts) > 2 else ""


class World:
    """All plans together. A value that is an id or a name becomes the resource it stands for."""

    LISTENERS = {
        "aws_vpn_connection": {"transit_gateway_attachment_id": ""},
        "aws_vpc": {"main_route_table_id": "#main", "default_route_table_id": "#main", "default_network_acl_id": "#acl"},
        "aws_ec2_transit_gateway": {"association_default_route_table_id": "#default", "propagation_default_route_table_id": "#default"},
        "aws_network_interface": {},
    }

    def __init__(self, plans):
        self.plans = plans
        self.resources = {r.id: r for p in plans.values() for r in p.resources.values()}
        self.unread = {}
        self.ids, self.names = {}, {}
        for r in self.resources.values():
            for side in (r.before, r.after):
                if not side:
                    continue
                # Azure gives a subnet's association the id of the subnet itself.
                if isinstance(side.get("id"), str) and "association" not in r.type:
                    self.ids[side["id"].lower()] = r.id
                for attr, suffix in self.LISTENERS.get(r.type, {}).items():
                    if isinstance(side.get(attr), str) and side[attr]:
                        self.ids[side[attr].lower()] = r.id + suffix
                if r.type.startswith("azurerm_") and isinstance(side.get("name"), str):
                    self.names[(r.workspace, r.type, side["name"].lower())] = r.id
        self.alias = {}
        for r in self.of_type("aws_default_route_table"):
            self.alias[r.id] = self.link(r, "after" if r.after else "before", "default_route_table_id")

    def of_type(self, *types):
        return [r for r in self.resources.values() if r.type in types]

    def named(self, r, side, attr, kind):
        value = (getattr(r, side) or {}).get(attr)
        return self.names.get((r.workspace, kind, str(value).lower()), f"?{kind}:{value}")

    def link(self, r, side, attr, value=None, unknown=None, expr=None):
        """The resource an attribute points at, or its raw id if no plan holds it, or None if it is empty."""
        if value is None and unknown is None:
            value = (getattr(r, side) or {}).get(attr)
            unknown = side == "after" and r.unknown.get(attr)
            expr = (r.written or {}).get(attr)
        if value:
            found = self.ids.get(str(value).lower(), str(value))
            return self.alias.get(found, found)
        if not unknown:
            return None
        plan = self.plans[r.workspace]
        refs = expr.get("references") if isinstance(expr, dict) else None
        found = {plan.resources[a].id + self.LISTENERS.get(plan.resources[a].type, {}).get(via, "") for a, via in plan.follow(refs or [], r)}
        if len(found) == 1:
            only = found.pop()
            return self.alias.get(only, only)
        self.unread[r.id] = f"{attr} is only known after apply and the plan does not say which resource it comes from"
        return f"?{r.id}.{attr}"

    def links(self, r, side, attr):
        """The same for a list of ids."""
        values = (getattr(r, side) or {}).get(attr) or []
        unknown = side == "after" and r.unknown.get(attr)
        if unknown is True or (isinstance(unknown, list) and any(unknown)):
            expr = (r.written or {}).get(attr) or {}
            plan = self.plans[r.workspace]
            found = [plan.resources[a].id for a, _ in plan.follow(expr.get("references") or [], r)]
            if not found:
                self.unread[r.id] = f"{attr} is only known after apply and the plan does not say which resource it comes from"
            return list(dict.fromkeys([self.ids.get(str(v).lower(), str(v)) for v in values if v] + found))
        return [self.ids.get(str(v).lower(), str(v)) for v in values]

    def blocks(self, r, side, attr):
        """Nested blocks such as a security group's own rules. Terraform also copies rules made by other
        resources into these attributes, so they count only if the configuration writes them here."""
        if r.written is not None and attr not in r.written:
            return []
        rows = (getattr(r, side) or {}).get(attr) or []
        unknown = r.unknown.get(attr) if side == "after" else None
        if unknown is True:
            self.unread[r.id] = f"{attr} is only known after apply"
        exprs = (r.written or {}).get(attr)
        exprs = exprs if isinstance(exprs, list) else []
        out = []
        for n, row in enumerate(rows):
            u = unknown[n] if isinstance(unknown, list) and n < len(unknown) and isinstance(unknown[n], dict) else {}
            # Sets come back in their own order, so a row finds its expression by the constants they share.
            mine = [e for e in exprs if all("constant_value" not in v or v["constant_value"] == row.get(k) for k, v in e.items() if isinstance(v, dict))]
            out.append((row, u, mine[0] if len(mine) == 1 else {}))
        return out

    def block_link(self, r, attr, block):
        row, unknown, expr = block
        return self.link(r, "after", attr, row.get(attr) or "", bool(unknown.get(attr)), expr.get(attr))
