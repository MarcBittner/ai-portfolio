"""Load the three files and remember which line every value came from."""

import json
import re

import hcl2
import yaml

MAX_CHARS = 80_000
MAX_DEPTH = 40


class InputError(ValueError):
    """The reader's file cannot be used; the message is shown as it is."""


class Map(dict):
    """A mapping that knows its lines. `line_of` falls back to the first line of the mapping."""

    def __init__(self, line, col, flow):
        super().__init__()
        self.line, self.col, self.flow = line, col, flow
        self.key_marks, self.value_nodes = {}, {}

    def line_of(self, key):
        return self.key_marks[key].line + 1 if key in self.key_marks else self.line


def _build(node, depth=0):
    if depth > MAX_DEPTH:
        raise InputError(f"nesting deeper than {MAX_DEPTH} levels is not read")
    if isinstance(node, yaml.MappingNode):
        out = Map(node.start_mark.line + 1, node.start_mark.column, node.flow_style)
        for k, v in node.value:
            key = str(k.value)
            out[key] = _build(v, depth + 1)
            out.key_marks[key], out.value_nodes[key] = k.start_mark, v
        return out
    if isinstance(node, yaml.SequenceNode):
        return [_build(v, depth + 1) for v in node.value]
    if node.tag.endswith(":bool"):
        return node.value.lower() in ("true", "yes", "on")
    if node.tag.endswith(":int"):
        return int(node.value) if re.fullmatch(r"-?\d+", node.value) else node.value
    if node.tag.endswith(":null"):
        return None
    return node.value


def _reject_aliases(text, name):
    for event in yaml.parse(text, Loader=yaml.SafeLoader):
        if isinstance(event, yaml.AliasEvent):
            raise InputError(f"{name}, line {event.start_mark.line + 1}: YAML aliases are not read. Write the value out.")


def _size(text, name):
    if not text.strip():
        raise InputError(f"{name} is empty. Paste a file, or press Reset sample data.")
    if len(text) > MAX_CHARS:
        raise InputError(f"{name} has {len(text):,} characters. The limit is {MAX_CHARS:,}.")
    # Thousands of open brackets cost the parsers seconds, so they are counted first.
    depth = 0
    for ch in text:
        depth += (ch in "[{(") - (ch in "]})")
        if depth > 200:
            raise InputError(f"{name}: nested too deeply to read.")


HCL_TOKENS = re.compile(r'#[^\n]*|//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\n|.', re.DOTALL)
MAX_OPERATORS = 200


def _expressions(text, name):
    """The Terraform parser goes one level deeper per operator. A long enough chain takes all memory of the server."""
    count, parens, line = 0, 0, 1
    for m in HCL_TOKENS.finditer(text):
        t = m[0]
        if t[0] == '"':
            count += sum(len(re.findall(r"[-+*/%?&|<>!.]", x)) for x in re.findall(r"\$\{[^}]*", t))
        elif t in "+-*/%?&|<>!.":
            count += 1
        elif t in ",{}" or (t == "\n" and parens <= 0):
            count = 0
        elif t in "()":
            parens += 1 if t == "(" else -1
        if count > MAX_OPERATORS:
            raise InputError(f"{name}, line {line}: this expression is too long to read.")
        line += t.count("\n")


def load_yaml(text, name="manifests.yaml"):
    _size(text, name)
    try:
        _reject_aliases(text, name)
        docs = [_build(n) for n in yaml.compose_all(text, Loader=yaml.SafeLoader) if n is not None]
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f", line {mark.line + 1}" if mark else ""
        raise InputError(f"{name}{where}: this is not valid YAML ({getattr(e, 'problem', None) or 'unreadable'}).") from e
    except RecursionError as e:
        raise InputError(f"{name}: nested too deeply to read.") from e
    out = []
    for d in docs:
        if isinstance(d, Map) and d.get("kind") == "List" and isinstance(d.get("items"), list):
            out += [i for i in d["items"] if isinstance(i, Map)]
        elif isinstance(d, Map):
            out.append(d)
    if not any(d.get("kind") for d in out):
        raise InputError(f"{name}: no Kubernetes object with a `kind` was found.")
    return out


def load_task(text, name="task-definition.json"):
    _size(text, name)
    try:
        json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"{name}, line {e.lineno}: this is not valid JSON ({e.msg}).") from e
    except RecursionError as e:
        raise InputError(f"{name}: nested too deeply to read.") from e
    # JSON is read a second time as YAML because that parser reports lines. It refuses tabs, JSON does not.
    try:
        doc = _build(yaml.compose(text.replace("\t", " "), Loader=yaml.SafeLoader))
    except (yaml.YAMLError, RecursionError) as e:
        raise InputError(f"{name}: this JSON could not be read.") from e
    if isinstance(doc, Map) and isinstance(doc.get("taskDefinition"), Map):
        doc = doc["taskDefinition"]
    if not isinstance(doc, Map) or not isinstance(doc.get("containerDefinitions"), list):
        raise InputError(f"{name}: no `containerDefinitions`. Paste the output of `aws ecs describe-task-definition`.")
    if not all(isinstance(c, Map) for c in doc["containerDefinitions"]) or not doc["containerDefinitions"]:
        raise InputError(f"{name}: `containerDefinitions` holds no container.")
    needs = doc.get("requiresCompatibilities") or doc.get("compatibilities") or []
    if "FARGATE" not in needs:
        raise InputError(f"{name}: this task is not marked for Fargate. The comparison starts from what Fargate gives you.")
    return doc


REF = re.compile(r"^\$\{\s*([\w.\-\[\]*]+)\s*\}$")


class Block(dict):
    def __init__(self, type_, name, body):
        super().__init__(body)
        self.type, self.name = type_, name

    @property
    def line(self):
        return self["__start_line__"]


class Terraform:
    def __init__(self, text, name="platform.tf"):
        _size(text, name)
        _expressions(text, name)
        try:
            raw = hcl2.loads(text if text.endswith("\n") else text + "\n", with_meta=True)
        except RecursionError as e:
            raise InputError(f"{name}: nested too deeply to read.") from e
        except Exception as e:
            line = getattr(e, "line", None)
            where = f", line {line}" if isinstance(line, int) and line > 0 else ""
            raise InputError(f"{name}{where}: this is not valid Terraform.") from e
        self.lines = text.split("\n")
        self.blocks = [
            Block(t, n, body)
            for r in raw.get("resource", [])
            for t, named in r.items()
            for n, body in named.items()
            if isinstance(body, dict)
        ]
        self.variables = {
            n: b.get("default") for v in raw.get("variable", []) for n, b in v.items() if isinstance(b, dict)
        }
        self.locals = {k: v for loc in raw.get("locals", []) for k, v in loc.items()}
        self.has_modules = bool(raw.get("module"))
        if not self.blocks:
            raise InputError(f"{name}: no `resource` block was found.")

    def all(self, *types):
        return [b for b in self.blocks if b.type in types]

    def get(self, type_, name):
        return next((b for b in self.blocks if b.type == type_ and b.name == name), None)

    def ref(self, value):
        """`${aws_subnet.app.id}` -> (block, "id")."""
        m = REF.match(value) if isinstance(value, str) else None
        parts = m[1].split(".") if m else []
        if len(parts) < 2:
            return None, None
        return self.get(parts[0], parts[1].split("[")[0]), ".".join(parts[2:])

    def value(self, v, depth=0):
        """Follow a reference to a literal; an unresolved reference comes back unchanged."""
        m = REF.match(v) if isinstance(v, str) else None
        if not m or depth > 8:
            return v
        head, _, rest = m[1].partition(".")
        if head == "var" and self.variables.get(rest) is not None:
            return self.value(self.variables[rest], depth + 1)
        if head == "local" and rest in self.locals:
            return self.value(self.locals[rest], depth + 1)
        block, attr = self.ref(v)
        if block is not None and attr in block:
            return self.value(block[attr], depth + 1)
        return v

    def values(self, v):
        v = self.value(v)
        return [self.value(x) for x in v] if isinstance(v, list) else ([] if v is None else [v])

    def line_of(self, block, attr):
        """The line of `attr` inside a block, or the block's first line."""
        start, end = block["__start_line__"], block["__end_line__"]
        for i in range(start, end + 1):
            if re.match(rf"\s*{re.escape(attr)}\s*(=|\{{)", self.lines[i - 1]):
                return i
        return start


def nested(block, *names):
    """First nested block along a path, or None."""
    for n in names:
        found = block.get(n)
        block = found[0] if isinstance(found, list) and found else found
        if not isinstance(block, dict):
            return None
    return block


def unquote_json(value):
    """The object inside `${jsonencode({...})}` or a JSON string, or None."""
    if not isinstance(value, str):
        return None
    m = re.match(r"^\$\{\s*jsonencode\((.*)\)\s*\}$", value, re.DOTALL)
    try:
        out = json.loads(m[1] if m else value)
    except (json.JSONDecodeError, RecursionError):
        return None
    return out if isinstance(out, dict) else None
