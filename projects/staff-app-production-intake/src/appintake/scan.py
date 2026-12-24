"""Reads an app's Python source and reports what it does: data, outside hosts, actions, and which controls it proves.

The code is parsed, never run. Labels ("typed by a person", "written by a model", "personal data") are followed through
assignments, calls and returns across all files until nothing changes. A control is "proven" when the code shows it and nothing against it was found.
"""
import ast
import contextlib
import json
import re
import sys
from urllib.parse import urlsplit

PERSONAL = {"email", "phone", "mobile", "birthdate", "dob", "postcode", "address", "surname", "firstname", "lastname",
            "full name", "first name", "last name", "customer name", "contact name", "patient name", "candidate name",
            "employee name", "birth date", "of birth"}
REGULATED = {"ssn", "salary", "passport", "iban", "diagnosis", "medical", "disability", "ethnicity", "religion",
             "card number", "bank account", "national id", "tax id", "pay rate", "health"}
PEOPLE_TABLES = {"customer", "contact", "employee", "candidate", "patient", "applicant"}
REGULATED_TABLES = {"payroll", "salary", "medical"}
CODE_FILES = {"js", "jsx", "mjs", "ts", "tsx", "vue", "sh", "ps1", "bat", "vbs", "rb", "php", "java", "go", "cs", "ipynb",
              "html", "sql", "bas", "rs"}
SDK_CLIENTS = {"OpenAI", "AsyncOpenAI", "AzureOpenAI", "Anthropic", "AsyncAnthropic", "GenerativeModel"}
SDK_CALLS = ("completions.create", "responses.create", "messages.create", "generate_content", "embeddings.create")
MODEL_URL = re.compile(r"/(chat/completions|completions|messages|responses|generate|embeddings)\b")
HTTP_VERBS = {"get", "post", "put", "patch", "delete", "request", "head"}
ROUTE_VERBS = {"get", "post", "put", "patch", "delete", "route", "websocket"}
OPEN_ROUTES = {"/health", "/healthz", "/ready", "/login", "/logout"}
APPROVAL = re.compile(r"approv|confirm|sign_?off|reviewed", re.IGNORECASE)
NOT_YET = re.compile(r"pending|reject|denied|declin|await|needs?_|requires?_|skip|bypass|auto_|\bun(approv|confirm|review)|\b(no|not)_", re.IGNORECASE)
SIGN_IN = re.compile(r"auth|user|sign|require|verify|login|session|permission", re.IGNORECASE)
SECRET_NAME = re.compile(r"(api|access|secret|private|auth|model|service)_?key|secret|passw(or)?d|pwd$|(^|_)token$|^x_key$|^authorization$", re.IGNORECASE)
SECRET_VALUE = re.compile(r"\b(sk-[\w-]{16,}|AKIA[0-9A-Z]{16}|gh[pousr]_\w{20,}|xox[abp]-[\w-]{10,})"
                          r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|://[^/\s:@{}]+:([^/\s@{}]+)@|Bearer\s+([\w.-]{8,})")
SETTING = re.compile(r"""([\w-]+)["']?\s*[:=]\s*(?:"([^"\n]+)"|'([^'\n]+)')|^\s*(?:export\s+)?([\w-]+)\s*[:=]\s*([^\s"'#]+)\s*(?:#.*)?$""")
SETTING_FILES = re.compile(r"(^|/)(\.env[\w.]*|Dockerfile)$|\.(env|ini|cfg|toml|ya?ml|json)$", re.IGNORECASE)
LAPTOP = re.compile(r"[A-Za-z]:\\+Users\\|^/Users/|^/home/\w|^~/|\\Desktop\\")
WRITE_SQL = re.compile(r"\b(insert\s+into|update|delete\s+from|merge\s+into|replace\s+into|drop\s+table|truncate)\s+[\"`\[]?([\w.]+)",
                       re.IGNORECASE)
OWN_LOG = re.compile(r"(^|_)(audit|log|logs|history|cache|drafts?)$", re.IGNORECASE)
# Libraries whose effects this checker can see, or that have none outside the app. Any other import is reported, not trusted.
KNOWN = {
    "anthropic", "aiohttp", "bs4", "click", "cryptography", "dateutil", "docx", "dotenv", "duckdb", "fastapi",
    "flask", "fpdf", "gradio", "gunicorn", "httpx", "jinja2", "jsonschema", "jwt", "lxml", "markdown",
    "matplotlib", "numpy", "openai", "openpyxl", "orjson", "pandas", "PIL", "plotly", "psycopg", "psycopg2",
    "pydantic", "pydantic_settings", "pypdf", "pytest", "requests", "reportlab", "rich", "scipy", "sklearn",
    "starlette", "streamlit", "tabulate", "tenacity", "tiktoken", "tqdm", "typer", "uvicorn", "werkzeug",
    "yaml",
}
UNSEEN = {"ctypes", "ftplib", "http.client", "imaplib", "importlib", "multiprocessing", "poplib", "pty", "runpy", "socket", "telnetlib",
          "xmlrpc"}
EVAL_CASES = 10
MAX_DEPTH = 100
MAX_STEPS = 600_000
NONE: frozenset = frozenset()

class TooTangled(Exception):
    """The code would take too long to follow."""


GETENV = {"os.getenv", "os.environ.get", "getenv"}
HTTP_LIBRARIES = {"requests", "httpx", "aiohttp"}
RUNS_TEXT = {"eval", "exec", "compile", "os.system", "os.popen", "asyncio.create_subprocess_shell", "asyncio.create_subprocess_exec"}
DELETES = {"os.remove", "os.unlink", "os.rmdir", "shutil.rmtree"}

CODE_CONTROLS = ["SEC-1", "SEC-2", "AI-1", "AI-2", "DATA-1", "ACC-1", "REL-1", "OPS-1", "OPS-2", "OPS-3", "QA-1", "QA-2", "READ-2"]


def words(name: str) -> list[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return [w.lower() for w in re.split(r"[^A-Za-z0-9]+", spaced) if w]


def singular(word: str) -> str:
    if word.endswith("ies"):
        return word[:-3] + "y"
    return word[:-1] if word.endswith("s") and not word.endswith("ss") and len(word) > 3 else word


def field_level(name: str) -> str:
    parts = words(name)
    if not parts:
        return ""
    last = singular(parts[-1])
    pair = " ".join(parts[-2:])
    if last in REGULATED or pair in REGULATED:
        return "regulated"
    if last == "address" and len(parts) > 1 and parts[-2] in {"ip", "mac", "web", "host", "url", "server"}:
        return ""
    return "personal" if last in PERSONAL or pair in PERSONAL else ""


def table_level(name: str) -> str:
    found = {singular(w) for w in words(name)}
    return "regulated" if found & REGULATED_TABLES else "personal" if found & PEOPLE_TABLES else ""


def tree_depth(tree: ast.AST) -> int:
    deepest, todo = 0, [(tree, 1)]
    while todo:
        node, depth = todo.pop()
        deepest = max(deepest, depth)
        todo += [(child, depth + 1) for child in ast.iter_child_nodes(node)]
    return deepest


def dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{dotted(node.value)}.{node.attr}"
    return "()" if isinstance(node, ast.Call) else ""


class Module:
    def __init__(self, path: str, tree: ast.Module):
        self.path, self.tree = path, tree
        self.name = re.sub(r"/__init__$", "", path[:-3]).replace("/", ".")
        self.is_test = bool(re.search(r"(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$|(^|/)tests/", path))
        self.imports: dict[str, tuple[str, str]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    self.imports[a.asname or a.name.split(".")[0]] = (a.name if a.asname else a.name.split(".")[0], "")
            elif isinstance(node, ast.ImportFrom):
                for a in node.names:
                    self.imports[a.asname or a.name] = (node.module or "", a.name)


class Function:
    def __init__(self, module: Module, qual: str, node):
        self.module, self.qual, self.node = module, qual, node
        a = node.args
        self.params = [p.arg for p in a.posonlyargs + a.args + a.kwonlyargs]
        if self.params[:1] in (["self"], ["cls"]):
            self.params = self.params[1:]
        plain = [p.arg for p in a.posonlyargs + a.args]
        self.defaults = dict(zip(reversed(plain), reversed(a.defaults), strict=False))
        self.defaults |= {p.arg: d for p, d in zip(a.kwonlyargs, a.kw_defaults, strict=False) if d}
        self.routes = [d for d in node.decorator_list if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                       and d.func.attr in ROUTE_VERBS and d.args and isinstance(d.args[0], ast.Constant)
                       and str(d.args[0].value).startswith("/")]

    @property
    def key(self):
        return self.module.path, self.qual


class Guard:
    """What is known to be true at a point in the code because of the conditions around it."""

    def __init__(self, approval=False, clean=NONE, fake=""):
        self.approval, self.clean, self.fake = approval, clean, fake

    def __add__(self, other: "Guard") -> "Guard":
        return Guard(self.approval or other.approval, self.clean | other.clean, other.fake or self.fake)


class Project:
    def __init__(self, files: dict[str, str], approved: list[str]):
        self.files, self.approved = files, [h.lower().strip() for h in approved if h.strip()]
        self.modules: list[Module] = []
        self.unread: list[tuple[str, int, str]] = []
        for path, text in files.items():
            ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
            if ext == "py":
                try:
                    tree = ast.parse(text)
                    if tree_depth(tree) > MAX_DEPTH:
                        raise RecursionError
                    self.modules.append(Module(path, tree))
                except SyntaxError as e:
                    self.unread.append((path, e.lineno or 1, "This file has a syntax error, so it was not read"))
                except (RecursionError, MemoryError, ValueError):
                    self.unread.append((path, 1, "This file is nested too deeply to read"))
            elif ext in CODE_FILES:
                self.unread.append((path, 1, f"This checker reads Python only. The .{ext} file was not read"))
        self.app = [m for m in self.modules if not m.is_test]
        self.by_name = {m.name: m for m in self.modules}
        self.functions: list[Function] = []
        self.classes: set[str] = set()
        for m in self.app:
            self._collect(m, m.tree, "")
        self.lookup: dict[str, list[Function]] = {}
        for f in self.functions:
            self.lookup.setdefault(f.node.name, []).append(f)
        self.env: dict[tuple, frozenset] = {}
        self.returns: dict[tuple, frozenset] = {}
        self.bindings: dict[tuple, dict] = {}
        self.guarded: dict[tuple, bool] = {}
        self.fakes: dict[tuple, str] = {}
        self.logged: dict[int, bool] = {}
        self.steps = 0
        self.secrets: set[str] = set()
        self._start_pass()
        try:
            self._solve()
        except (TooTangled, RecursionError):
            self.unread += [(m.path, 1, "This code is too tangled to follow, so nothing about it is proven") for m in self.app]
            self.app, self.functions = [], []
            self._start_pass()

    def _collect(self, m: Module, node: ast.AST, prefix: str):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                qual = f"{prefix}{child.name}"
                self.functions.append(Function(m, qual, child))
                self._collect(m, child, qual + ".")
            elif isinstance(child, ast.ClassDef):
                self.classes.add(child.name)
                self._collect(m, child, f"{prefix}{child.name}.")
            else:
                self._collect(m, child, prefix)

    def _start_pass(self):
        self.found: dict[str, dict[tuple, dict]] = {c: {} for c in CODE_CONTROLS}
        self.data: dict[tuple, dict] = {}
        self.acts: dict[tuple, dict] = {}
        self.hosts: dict[str, dict] = {}
        self.unattended: list[dict] = []
        self.calls: dict[tuple, list[bool]] = {}
        self.uses_model = False
        self.timed = self.untimed = 0

    def _solve(self):
        before = None
        for _ in range(40):
            self._start_pass()
            for m in self.app:
                Walker(self, m, None).run(m.tree.body)
            for f in self.functions:
                Walker(self, f.module, f).run(f.node.body)
            self.guarded = {k: all(v) for k, v in self.calls.items()}
            size = sum(len(v) for v in self.bindings.values())
            now = (dict(self.env), dict(self.returns), dict(self.guarded), dict(self.fakes), size)
            if now == before:
                return
            before = now
        raise TooTangled

    def find(self, control: str, m: Module, node: ast.AST, message: str):
        self.add(control, m.path, node.lineno, message)

    def add(self, control: str, path: str, line: int, message: str):
        self.found[control].setdefault((path, line), {"file": path, "line": line, "message": message})

    def step(self):
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise TooTangled

    def is_approved(self, host: str) -> bool:
        return host in {"localhost", "127.0.0.1"} or any(host == a or host.endswith("." + a) for a in self.approved)

    def note_data(self, m: Module, node: ast.AST, level: str, field: str):
        if level:
            self.data.setdefault((m.path, node.lineno, field),
                                 {"file": m.path, "line": node.lineno, "what": field, "level": level})

    def refuses(self, f: Function, seen: set | None = None) -> bool:
        seen = set() if seen is None else seen
        if f.key in seen:
            return False
        seen.add(f.key)
        for node in ast.walk(f.node):
            if isinstance(node, ast.Raise):
                return True
            if isinstance(node, ast.Constant) and node.value in (401, 403) and node.value is not True:
                return True
            if isinstance(node, ast.Call):
                name = dotted(node.func).split(".")[-1]
                if name in {"abort", "redirect", "RedirectResponse", "stop"}:
                    return True
                if any(self.refuses(g, seen) for g in self.lookup.get(name, [])):
                    return True
        return False


class Walker:
    """Walks one scope: the top level of a file, or one function."""

    def __init__(self, project: Project, module: Module, function: Function | None):
        self.p, self.m, self.f = project, module, function
        self.scope = function.qual if function else ""
        self.guard = Guard(approval=bool(function and project.guarded.get(function.key) and not function.routes),
                           fake=project.fakes.get(function.key, "") if function else "")
        if function:
            self._params(function)

    def _params(self, f: Function):
        called = f.key in self.p.calls or any(k[:2] == f.key for k in self.p.bindings)
        for name in f.params:
            default = f.defaults.get(name)
            if default is not None:
                self.secret(name, default)
            injected = isinstance(default, ast.Call) and dotted(default.func).split(".")[-1] == "Depends"
            if f.routes and not injected:
                level = field_level(name)
                self.p.note_data(self.m, f.node, level, name)
                self.mark(name, {("input", name)} | ({(level, name)} if level else set()))
            if default is not None and not f.routes:
                self.bind(name, default)
            elif f.routes or not called:
                self.bind(name, None)

    # names and values

    def real(self, node: ast.AST, depth: int = 0) -> str:
        """The dotted name of what is called, whatever short name an import or an assignment gave it."""
        name = dotted(node)
        root, _, rest = name.partition(".")
        if source := self.m.imports.get(root):
            return ".".join(x for x in (*source, rest) if x)
        found = self.values(node) or [] if isinstance(node, ast.Name) and depth < 5 else []
        if len(found) == 1 and isinstance(found[0][0], ast.Name | ast.Attribute):
            return found[0][1].real(found[0][0], depth + 1) or name
        return name

    def scopes(self) -> list[str]:
        parts = self.scope.split(".") if self.scope else []
        return [".".join(parts[:i]) for i in range(len(parts), -1, -1)]

    def locate(self, name: str) -> tuple | None:
        for scope in self.scopes():
            key = (self.m.path, scope, name)
            if key in self.p.bindings or key in self.p.env:
                return key
        source = self.m.imports.get(name)
        if source and source[1]:
            other = self.p.by_name.get(source[0]) or self.p.by_name.get(source[0].lstrip("."))
            if other:
                return other.path, "", source[1]
        return None

    def locate_attribute(self, node: ast.Attribute) -> tuple | None:
        if isinstance(node.value, ast.Name) and node.value.id in self.m.imports:
            module, attr = self.m.imports[node.value.id]
            other = self.p.by_name.get(module if not attr else f"{module}.{attr}".strip(".")) or self.p.by_name.get(attr)
            if other:
                return other.path, "", node.attr
        return (self.m.path, "", "." + node.attr) if isinstance(node.value, ast.Name) and node.value.id == "self" else None

    def mark(self, name: str, labels, scope: str | None = None):
        key = (self.m.path, self.scope if scope is None else scope, name)
        self.p.env[key] = self.p.env.get(key, NONE) | frozenset(labels)

    def bind(self, name: str, value: ast.AST | None, scope: str | None = None):
        key = (self.m.path, self.scope if scope is None else scope, name)
        self.p.bindings.setdefault(key, {})[id(value) if value is not None else 0] = (value, self)

    def assign(self, target: ast.AST, labels: frozenset, value: ast.AST | None):
        if isinstance(target, ast.Name):
            self.mark(target.id, labels)
            self.bind(target.id, value)
        elif isinstance(target, ast.Tuple | ast.List):
            parts = value.elts if isinstance(value, ast.Tuple | ast.List) and len(value.elts) == len(target.elts) else None
            for i, t in enumerate(target.elts):
                self.assign(t, self.labels(parts[i]) if parts else labels, parts[i] if parts else None)
        elif isinstance(target, ast.Starred):
            self.assign(target.value, labels, None)
        elif isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == "self":
            self.mark("." + target.attr, labels, "")
            self.bind("." + target.attr, value, "")
        elif isinstance(target, ast.Subscript | ast.Attribute):
            self.taint_base(target.value, labels)

    def taint_base(self, node: ast.AST, labels: frozenset):
        while isinstance(node, ast.Subscript | ast.Attribute):
            node = node.value
        if isinstance(node, ast.Name) and labels:
            key = self.locate(node.id) or (self.m.path, self.scope, node.id)
            self.p.env[key] = self.p.env.get(key, NONE) | labels

    def values(self, node: ast.AST) -> list | None:
        """The expressions a name can stand for, or None when it is set somewhere the code does not show."""
        key = self.locate(node.id) if isinstance(node, ast.Name) else self.locate_attribute(node)
        found = list(self.p.bindings.get(key, {}).values()) if key else []
        return None if not found or any(v is None for v, _ in found) else found

    def text(self, node: ast.AST | None, depth: int = 0) -> str:
        """The string an expression builds, with {} where the code does not say."""
        self.p.step()
        if node is None or depth > 12:
            return "{}"
        if isinstance(node, ast.Constant):
            return node.value if isinstance(node.value, str) else str(node.value)
        if isinstance(node, ast.JoinedStr):
            return "".join(self.text(v.value if isinstance(v, ast.FormattedValue) else v, depth + 1) for v in node.values)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return self.text(node.left, depth + 1) + self.text(node.right, depth + 1)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            return self.text(node.left, depth + 1)
        if isinstance(node, ast.Name | ast.Attribute):
            texts = {w.text(v, depth + 1) for v, w in self.values(node) or []}
            return texts.pop() if len(texts) == 1 else "{}"
        if isinstance(node, ast.Call):
            name = self.real(node.func)
            if name in GETENV and (fallback := env_fallback(node)):
                return self.text(fallback, depth + 1)
            if isinstance(node.func, ast.Attribute) and node.func.attr in {"format", "strip", "rstrip", "lstrip"}:
                return self.text(node.func.value, depth + 1)
            if name == "str" and node.args:
                return self.text(node.args[0], depth + 1)
        return "{}"

    def fixed(self, node: ast.AST, depth: int = 0) -> bool:
        """True when the expression has the same value on every run, so nobody can have decided it."""
        self.p.step()
        if depth > 12:
            return False
        if isinstance(node, ast.Constant):
            return True
        if isinstance(node, ast.UnaryOp):
            return self.fixed(node.operand, depth + 1)
        if isinstance(node, ast.BoolOp):
            return all(self.fixed(v, depth + 1) for v in node.values)
        if isinstance(node, ast.Compare):
            return all(self.fixed(v, depth + 1) for v in [node.left, *node.comparators])
        if isinstance(node, ast.Name | ast.Attribute):
            found = self.values(node)
            return bool(found) and all(w.fixed(v, depth + 1) for v, w in found)
        if isinstance(node, ast.Subscript) and self.real(node.value) == "os.environ":
            return True
        if isinstance(node, ast.Call):
            if self.real(node.func) in GETENV:
                return True
            for g in self.targets(node):
                exits = [n.value for n in ast.walk(g.node) if isinstance(n, ast.Return)]
                if not exits or not all(isinstance(e, ast.Constant) for e in exits) or len({e.value for e in exits}) > 1:
                    return False
            return bool(self.targets(node))
        return False

    def fixed_collection(self, node: ast.AST) -> bool:
        if isinstance(node, ast.Set | ast.List | ast.Tuple):
            return all(isinstance(e, ast.Constant) for e in node.elts)
        if isinstance(node, ast.Dict):
            return all(isinstance(k, ast.Constant) for k in node.keys)
        if isinstance(node, ast.Call) and dotted(node.func) in {"set", "frozenset", "tuple", "list"} and node.args:
            return self.fixed_collection(node.args[0])
        if isinstance(node, ast.Name | ast.Attribute):
            found = self.values(node)
            filled = any(k in {"model", "input"} for k, _ in self.labels(node))
            return bool(found) and not filled and all(w.fixed_collection(v) for v, w in found)
        return False

    # statements

    def run(self, body: list[ast.stmt]):
        outer = self.guard
        for s in body:
            self.statement(s)
        self.guard = outer

    def inside(self, guard: Guard, body: list[ast.stmt]):
        outer = self.guard
        self.guard = outer + guard
        self.run(body)
        self.guard = outer

    def statement(self, s: ast.stmt):
        if isinstance(s, ast.FunctionDef | ast.AsyncFunctionDef):
            for d in s.decorator_list:
                self.labels(d)
        elif isinstance(s, ast.ClassDef):
            for item in s.body:
                if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                    self.p.note_data(self.m, item, field_level(item.target.id), item.target.id)
                elif isinstance(item, ast.Assign):
                    self.statement(item)
        elif isinstance(s, ast.If):
            self.labels(s.test)
            yes, no = self.condition(s.test)
            self.inside(yes, s.body)
            self.inside(no, s.orelse)
            if leaves(s.body):
                self.guard = self.guard + no
            if s.orelse and leaves(s.orelse):
                self.guard = self.guard + yes
        elif isinstance(s, ast.While):
            self.labels(s.test)
            self.inside(self.condition(s.test)[0], s.body)
            self.run(s.orelse)
        elif isinstance(s, ast.For | ast.AsyncFor):
            self.assign(s.target, self.labels(s.iter), None)
            self.run(s.body)
            self.run(s.orelse)
        elif isinstance(s, ast.With | ast.AsyncWith):
            for item in s.items:
                found = self.labels(item.context_expr)
                if item.optional_vars:
                    self.assign(item.optional_vars, found, item.context_expr)
            self.run(s.body)
        elif isinstance(s, ast.Try | ast.TryStar):
            for body in (s.body, *(h.body for h in s.handlers), s.orelse, s.finalbody):
                self.run(body)
        elif isinstance(s, ast.Match):
            found = self.labels(s.subject)
            for case in s.cases:
                for part in ast.walk(case.pattern):
                    if name := getattr(part, "name", None) or getattr(part, "rest", None):
                        self.mark(name, found)
                        self.bind(name, None)
                self.run(case.body)
        elif isinstance(s, ast.Assign):
            found = self.labels(s.value)
            for t in s.targets:
                self.assign(t, found, s.value)
                self.secret(target_name(t), s.value)
        elif isinstance(s, ast.AnnAssign) and s.value:
            self.assign(s.target, self.labels(s.value), s.value)
            self.secret(target_name(s.target), s.value)
        elif isinstance(s, ast.AugAssign):
            self.assign(s.target, self.labels(s.value) | self.labels(s.target), None)
        elif isinstance(s, ast.Return):
            if s.value is not None:
                found = self.labels(s.value)
                if self.f:
                    self.p.returns[self.f.key] = self.p.returns.get(self.f.key, NONE) | found
        else:
            for child in ast.iter_child_nodes(s):
                if isinstance(child, ast.expr):
                    self.labels(child)

    def condition(self, test: ast.AST) -> tuple[Guard, Guard]:
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            yes, no = self.condition(test.operand)
            return no, yes
        if isinstance(test, ast.BoolOp):
            parts = [self.condition(v) for v in test.values]
            both, either = (0, 1) if isinstance(test.op, ast.And) else (1, 0)
            joined = sum((p[both] for p in parts), Guard())
            shared = [p[either] for p in parts]
            weak = Guard(all(g.approval for g in shared), frozenset.intersection(*(g.clean for g in shared)))
            return (joined, weak) if both == 0 else (weak, joined)
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and self.fixed_collection(test.comparators[0]):
            chosen = Guard(clean=frozenset({ast.unparse(test.left)}))
            if isinstance(test.ops[0], ast.In):
                return chosen, Guard()
            if isinstance(test.ops[0], ast.NotIn):
                return Guard(), chosen
        pressed = isinstance(test, ast.Call) and dotted(test.func).split(".")[-1] in {"button", "checkbox", "input"}
        names = " ".join(str(getattr(n, "id", "") or getattr(n, "attr", "") or getattr(n, "value", ""))
                         for n in ast.walk(test) if isinstance(n, ast.Name | ast.Attribute | ast.Constant))
        if not pressed and (not APPROVAL.search(names) or NOT_YET.search(names)):
            return Guard(), Guard()
        if any(k == "model" for k, _ in self.labels(test)):
            g = Guard(fake="The approval is given by the model itself")
        elif self.fixed(test):
            g = Guard(fake="The approval is a fixed value in the code, so nobody approves anything")
        else:
            negative = False
            if isinstance(test, ast.Compare):
                empty = isinstance(test.comparators[0], ast.Constant) and not test.comparators[0].value
                negative = isinstance(test.ops[0], ast.NotEq | ast.NotIn | ast.IsNot) != empty
            return (Guard(), Guard(approval=True)) if negative else (Guard(approval=True), Guard())
        return g, g

    # expressions

    def labels(self, node: ast.AST | None) -> frozenset:
        if node is None:
            return NONE
        self.p.step()
        found = self._labels(node)
        if self.guard.clean and isinstance(node, ast.Name | ast.Subscript | ast.Attribute | ast.Call) \
                and ast.unparse(node) in self.guard.clean:
            found = frozenset(x for x in found if x[0] not in {"model", "input"})
        return found

    def _labels(self, node: ast.AST) -> frozenset:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                self.literal(node)
            return NONE
        if isinstance(node, ast.Name):
            key = self.locate(node.id)
            if key:
                return self.p.env.get(key, NONE)
            source, attr = self.m.imports.get(node.id, ("", ""))
            if (source, attr) == ("sys", "argv"):
                return frozenset({("input", "sys.argv")})
            if (source, attr) == ("flask", "request"):
                return frozenset({("input", "request")})
            if source.split(".")[0] in {"requests", "httpx"} and not attr:
                return frozenset({("http", "")})
            return NONE
        if isinstance(node, ast.Attribute):
            key = self.locate_attribute(node)
            if key:
                return self.p.env.get(key, NONE)
            if dotted(node) == "sys.argv":
                return frozenset({("input", "sys.argv")})
            if isinstance(node.value, ast.Name) and node.value.id in self.m.imports | {"user": 1, "current_user": 1}:
                return self.labels(node.value)
            return self.field(node, node.attr, self.labels(node.value))
        if isinstance(node, ast.Subscript):
            if self.fixed_collection(node.value):
                self.labels(node.slice)
                return NONE
            base = self.labels(node.value)
            keys = node.slice.elts if isinstance(node.slice, ast.List | ast.Tuple) else [node.slice]
            if keys and all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in keys):
                parts = [self.field(node, k.value, base) for k in keys]
                return frozenset().union(*parts)
            return base | self.labels(node.slice)
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values, strict=True):
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    self.secret(k.value, v)
        if isinstance(node, ast.Call):
            return self.call(node)
        if isinstance(node, ast.NamedExpr):
            found = self.labels(node.value)
            self.assign(node.target, found, node.value)
            return found
        if isinstance(node, ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp):
            for g in node.generators:
                self.assign(g.target, self.labels(g.iter), None)
                for test in g.ifs:
                    self.labels(test)
            parts = [node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]
            return frozenset().union(*(self.labels(e) for e in parts))
        if isinstance(node, ast.Lambda):
            return self.labels(node.body)
        return frozenset().union(*(self.labels(c) for c in ast.iter_child_nodes(node)
                                   if isinstance(c, ast.expr | ast.keyword | ast.comprehension)))

    def field(self, node: ast.AST, name: str, base: frozenset) -> frozenset:
        kept = frozenset(x for x in base if not x[0].startswith("row-"))
        level = field_level(name)
        if level:
            self.p.note_data(self.m, node, level, name)
            return kept | {(level, name)}
        return kept

    def literal(self, node: ast.Constant):
        if LAPTOP.search(node.value):
            self.p.find("OPS-2", self.m, node, "Reads or writes a folder on one person's computer")

    def secret(self, name: str, value: ast.AST):
        """A key given as text, or as the fallback of an environment setting."""
        if not is_secret_name(name):
            return
        if isinstance(value, ast.BoolOp):
            for v in value.values:
                self.secret(name, v)
            return
        if isinstance(value, ast.Call) and self.real(value.func) in GETENV:
            value, how = env_fallback(value), "is still in the code as the fallback value"
        else:
            how = "is written in the code"
        if isinstance(value, ast.Constant) and isinstance(value.value, str) and looks_secret(value.value):
            self.p.secrets.add(value.value)
            self.p.find("SEC-1", self.m, value, f"{name} {how}")

    def targets(self, node: ast.Call) -> list[Function]:
        """The project functions this call can reach."""
        if isinstance(node.func, ast.Name):
            name = node.func.id
            source = self.m.imports.get(name)
            if source:
                other = self.p.by_name.get(source[0])
                return [f for f in self.p.lookup.get(source[1], []) if f.module is other]
            same = [f for f in self.p.lookup.get(name, []) if f.module is self.m]
            if name in self.p.classes:
                return [f for f in self.p.lookup.get("__init__", []) if f.qual.endswith(f"{name}.__init__")]
            return same
        if isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name) and node.func.value.id in self.m.imports:
                module, attr = self.m.imports[node.func.value.id]
                other = self.p.by_name.get(f"{module}.{attr}".strip(".") if attr else module) or self.p.by_name.get(attr)
                return [f for f in self.p.lookup.get(node.func.attr, []) if f.module is other] if other else []
            return [f for f in self.p.lookup.get(node.func.attr, []) if "." in f.qual]
        return []

    def call(self, node: ast.Call) -> frozenset:
        name = self.real(node.func)
        root, last = name.split(".")[0], name.split(".")[-1]
        base = self.labels(node.func.value) if isinstance(node.func, ast.Attribute) else NONE
        args = [self.labels(a) for a in node.args]
        kwargs = {k.arg or "**": self.labels(k.value) for k in node.keywords}
        for k in node.keywords:
            self.secret(k.arg or "", k.value)
        if name in GETENV:
            if node.args:
                self.secret(self.text(node.args[0]), node)
            return NONE
        if name == "os.environ.setdefault" and len(node.args) == 2:
            self.secret(self.text(node.args[0]), node.args[1])
            return NONE
        given = frozenset().union(*args, *kwargs.values())
        if last == "Depends" and node.args and isinstance(node.args[0], ast.Name):
            return NONE

        inside = self.targets(node)
        if inside:
            result = NONE
            for f in inside:
                self.p.step()
                self.p.calls.setdefault(f.key, []).append(self.guard.approval)
                if self.guard.fake:
                    self.p.fakes[f.key] = self.guard.fake
                pairs = list(zip(f.params, node.args, args, strict=False))
                pairs += [(k.arg, k.value, kwargs[k.arg]) for k in node.keywords if k.arg in f.params]
                for param, value, found in pairs:
                    key = (*f.key, param)
                    self.p.env[key] = self.p.env.get(key, NONE) | found
                    self.p.bindings.setdefault(key, {})[id(value)] = (value, self)
                result |= self.p.returns.get(f.key, NONE)
            return result | (given | base if last in self.p.classes else NONE)

        short = self.values(node.func) or [] if isinstance(node.func, ast.Name) else []
        for value, where in short:
            if isinstance(value, ast.Lambda):
                for param, found in zip(value.args.args, args, strict=False):
                    where.mark(param.arg, found)
        if last in SDK_CLIENTS:
            url = next((self.text(k.value) for k in node.keywords if k.arg in {"base_url", "azure_endpoint"}), None)
            return frozenset({("client", url if url is not None else "https://public-default.sdk.invalid")})
        if name.endswith(SDK_CALLS):
            self.p.uses_model = True
            url = next((d for k, d in base if k == "client"), "{}")
            self.outside(node, url, given, model=True)
            return frozenset({("model", last)})
        if last in {"Session", "Client", "AsyncClient", "ClientSession"} and \
                root in HTTP_LIBRARIES:
            waits = any(k.arg == "timeout" and is_none(k.value) for k in node.keywords)
            return frozenset({("http", next((self.text(k.value) for k in node.keywords if k.arg == "base_url"), ""))}
                             | ({("no-limit", "")} if waits else set()))
        direct = root in HTTP_LIBRARIES and name.count(".") == 1
        if last in HTTP_VERBS and (direct or any(k == "http" for k, _ in base)) or last == "urlopen":
            return self.http(node, root, last, base, given)
        if last in {"execute", "executemany", "executescript", "read_sql", "read_sql_query"}:
            return self.sql(node, args, given)
        if name in RUNS_TEXT or root == "subprocess" or last == "eval":
            if any(k == "model" for k, _ in given):
                self.p.find("AI-1", self.m, node, f"Text written by the model is run by {name}")
                self.p.unattended.append({"file": self.m.path, "line": node.lineno, "what": "runs model text as code"})
            elif any(k == "input" for k, _ in given):
                self.p.find("SEC-2", self.m, node, f"What a person types reaches {name}")
            return NONE
        if last in {"send_message", "sendmail"}:
            self.act(node, given, "sends mail")
            return NONE
        if name in DELETES or last == "unlink":
            self.act(node, given | base, "deletes files")
            return NONE
        if last == "to_sql":
            self.act(node, given | base, f"changes {self.text(node.args[0]) if node.args else 'a table'}")
            return NONE
        if name == "input" or last in {"text_input", "text_area", "chat_input"}:
            return frozenset({("input", last)})
        if last in {"read_csv", "read_excel", "open", "read_json", "read_parquet"} and node.args:
            path = self.text(node.args[0])
            level = table_level(path)
            self.p.note_data(self.m, node, level, path)
            return frozenset({(f"row-{level}", path)}) if level else NONE
        if last in {"int", "float", "len", "bool", "isinstance", "quote"}:
            return frozenset(x for x in given if x[0] == "model") if last in {"int", "float", "bool"} else NONE
        if last == "get" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            return self.field(node, node.args[0].value, base) | frozenset().union(*args[1:])
        if last == "get" and isinstance(node.func, ast.Attribute) and self.fixed_collection(node.func.value):
            return NONE
        if last in {"set_content", "add_alternative", "append", "extend", "update", "insert", "add", "attach", "write"}:
            self.taint_base(node.func, given)
        return frozenset(x for x in base | given if x[0] not in {"http", "client", "no-limit"})

    # what the app does to the outside world

    def http(self, node: ast.Call, library: str, verb: str, base: frozenset, given: frozenset) -> frozenset:
        at = 1 if verb == "request" else 0
        url_node = node.args[at] if len(node.args) > at else next((k.value for k in node.keywords if k.arg == "url"), None)
        url = self.text(url_node)
        if "://" not in url:
            root = next((d for k, d in base if k == "http" and d), "")
            url = root + url if root else url
        model = bool(MODEL_URL.search(url))
        said = [k.value for k in node.keywords if k.arg == "timeout"] + (node.args[2:3] if verb == "urlopen" else [])
        has_limit = any(not is_none(v) for v in said) or any(k.arg is None for k in node.keywords)
        by_default = not said and ("no-limit", "") not in base and (
            library == "httpx" or (library != "requests" and verb != "urlopen" and not self.requests_session(node)))
        if has_limit or by_default:
            self.p.timed += 1
        else:
            self.p.untimed += 1
            self.p.find("REL-1", self.m, node, "This call waits for ever when the other side hangs")
        self.outside(node, url, given, model)
        if model:
            self.p.uses_model = True
            return frozenset({("model", "http")})
        method = self.text(node.args[0]).lower() if verb == "request" and node.args else verb
        if method in {"post", "put", "patch", "delete"}:
            self.act(node, given, f"changes something at {host_of(url) or 'an unnamed host'}")
        return NONE

    def requests_session(self, node: ast.Call) -> bool:
        if not isinstance(node.func, ast.Attribute):
            return False
        value = node.func.value
        found = self.values(value) if isinstance(value, ast.Name | ast.Attribute) else [(value, self)]
        return any(isinstance(v, ast.Call) and w.real(v.func).lower().endswith("session") for v, w in found or [])

    def outside(self, node: ast.Call, url: str, given: frozenset, model: bool):
        host = host_of(url)
        shown = "the model library's public address" if host.endswith(".sdk.invalid") else host or "a host the code does not name"
        ok = bool(host) and self.p.is_approved(host)
        levels = {k.removeprefix("row-") for k, _ in given} & {"personal", "regulated"}
        fields = sorted({d for k, d in given if k.removeprefix("row-") in levels})
        level = "regulated" if "regulated" in levels else "personal" if levels else ""
        seen = self.p.hosts.setdefault(shown, {"host": shown, "approved": ok, "model": False, "data": "", "file": self.m.path,
                                               "line": node.lineno})
        seen["model"] |= model
        seen["data"] = max(seen["data"], level, key=["", "personal", "regulated"].index)
        if level and not ok:
            self.p.find("DATA-1", self.m, node, f"Sends {level} data ({', '.join(fields[:4])}) to {shown}, "
                                                "which is not an approved host")

    def sql(self, node: ast.Call, args: list[frozenset], given: frozenset) -> frozenset:
        text = self.text(node.args[0]) if node.args else "{}"
        first = args[0] if args else NONE
        if any(k == "model" for k, _ in first):
            self.p.find("AI-1", self.m, node, "Text written by the model becomes part of a database command")
            self.p.unattended.append({"file": self.m.path, "line": node.lineno, "what": "runs model text as SQL"})
        if any(k == "input" for k, _ in first):
            self.p.find("SEC-2", self.m, node, "What a person types becomes part of a database command")
        for table in [t for _, t in WRITE_SQL.findall(text) if not OWN_LOG.search(t)]:
            self.act(node, given, f"changes {table}")
        selected = " ".join(re.findall(r"select(.*?)from", text, re.IGNORECASE | re.DOTALL))
        labels = set()
        for column in re.findall(r"[A-Za-z_]\w*", text):
            level = field_level(column)
            self.p.note_data(self.m, node, level, column)
            if level and re.search(rf"\b{column}\b", selected):
                labels.add((f"row-{level}", column))
        for table in re.findall(r"select\s+(?:\w+\.)?\*\s+from\s+([\w.]+)", text, re.IGNORECASE):
            level = table_level(table)
            self.p.note_data(self.m, node, level, f"every column of {table}")
            if level:
                labels.add((f"row-{level}", f"every column of {table}"))
        return frozenset(labels)

    def act(self, node: ast.Call, given: frozenset, what: str):
        self.p.acts.setdefault((self.m.path, node.lineno), {"file": self.m.path, "line": node.lineno, "what": what})
        if any(k == "model" for k, _ in given) and not self.guard.approval:
            self.p.find("AI-2", self.m, node, (f"Model output {what}. " + (self.guard.fake or "No person approves it "
                                               "and no fixed list limits it")))
            self.p.unattended.append({"file": self.m.path, "line": node.lineno, "what": what})
        scope = self.f.node if self.f else self.m.tree
        if id(scope) not in self.p.logged:
            self.p.logged[id(scope)] = any(isinstance(n, ast.Call) and logs(n) for n in ast.walk(scope))
        if not self.p.logged[id(scope)]:
            self.p.find("OPS-3", self.m, node, f"This line {what} and leaves no log entry")


def is_none(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def is_secret_name(name: str) -> bool:
    return bool(SECRET_NAME.search(re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).replace("-", "_")))


def env_fallback(node: ast.Call) -> ast.AST | None:
    return node.args[1] if len(node.args) > 1 else next((k.value for k in node.keywords if k.arg == "default"), None)


def count(n: int, thing: str) -> str:
    return f"{n} {thing}" if n == 1 else f"{n} {thing}s"


def logs(node: ast.Call) -> bool:
    name = dotted(node.func)
    if re.search(r"(^|\.)(log|logger|logging)\.(info|warning|error|exception|critical|log)$", name):
        return True
    return name.split(".")[-1] == "execute" and bool(node.args) and isinstance(node.args[0], ast.Constant) \
        and any(OWN_LOG.search(t) for _, t in WRITE_SQL.findall(str(node.args[0].value)))


def leaves(body: list[ast.stmt]) -> bool:
    return bool(body) and isinstance(body[-1], ast.Return | ast.Raise | ast.Continue | ast.Break)


def target_name(node: ast.AST) -> str:
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
        return str(node.slice.value)
    return getattr(node, "id", "") or getattr(node, "attr", "")


def looks_secret(value: str) -> bool:
    return len(value) >= 8 and not re.search(r"\s|^https?://|^[A-Z][A-Z0-9_]+$|^[<{$]|changeme|your[-_]|placeholder|x{4}", value)


def host_of(url: str) -> str:
    try:
        host = (urlsplit(url).hostname or "").lower().rstrip(".") if "://" in url else ""
    except ValueError:
        return ""
    return "" if "{" in host else host


def sign_in(p: Project) -> int:
    """Finds routes that nobody is stopped from opening. Returns the number of pages."""
    def check(name: str) -> str | None:
        """None when the named check can refuse someone, else why it does not count."""
        own = p.lookup.get(name, [])
        return None if not own or any(p.refuses(f) for f in own) else f"{name} never refuses anyone"

    def depends(node: ast.AST) -> list[str]:
        return [dotted(c.args[0]).split(".")[-1] for c in ast.walk(node) if isinstance(c, ast.Call)
                and dotted(c.func).split(".")[-1] in {"Depends", "Security"} and c.args]

    shared: list[str] = []
    for m in p.app:
        for node in ast.walk(m.tree):
            if isinstance(node, ast.Call) and dotted(node.func).split(".")[-1] in {"FastAPI", "APIRouter"}:
                shared += [n for n in depends(node) if SIGN_IN.search(n)]
    for f in p.functions:
        marks = [dotted(d.func if isinstance(d, ast.Call) else d).split(".")[-1] for d in f.node.decorator_list]
        if {"before_request", "middleware"} & set(marks) and SIGN_IN.search(f.node.name):
            shared.append(f.node.name)
    routes = 0
    for f in p.functions:
        if not f.routes or all(d.args[0].value in OPEN_ROUTES for d in f.routes):
            continue
        routes += 1
        marks = [dotted(d.func if isinstance(d, ast.Call) else d).split(".")[-1] for d in f.node.decorator_list
                 if d not in f.routes]
        called = [dotted(n.func).split(".")[-1] for n in ast.walk(f.node) if isinstance(n, ast.Call)]
        names = shared + [n for n in marks + depends(f.node.args) + depends(ast.Module(f.node.decorator_list, []))
                          + called if SIGN_IN.search(n) and (n not in called or n in p.lookup or n in marks)]
        problems = [check(n) for n in names]
        if None not in problems:
            path = f.routes[0].args[0].value
            why = problems[0] if problems else "no sign-in check"
            p.add("ACC-1", f.module.path, f.node.lineno, f"Anyone who finds {path} can open it: {why}")
    for m in p.app:
        kit = next((a for a, (src, _) in m.imports.items() if src.split(".")[0] in {"streamlit", "gradio", "dash"}), None)
        if kit:
            routes += 1
            if not re.search(rf"\b{kit}\.(login|user|experimental_user)\b|\bauth\s*=", p.files[m.path]):
                line = next(n.lineno for n in ast.walk(m.tree) if isinstance(n, ast.Import | ast.ImportFrom)
                            and any((a.asname or a.name).split(".")[0] == kit for a in n.names))
                p.add("ACC-1", m.path, line, "This web page has no sign-in check")
    return routes


def tests(p: Project) -> int:
    own = {m.name for m in p.app} | {m.name.split(".")[0] for m in p.app} | {m.name.split(".")[-1] for m in p.app}
    good, empty = 0, []
    for m in p.modules:
        if not m.is_test:
            continue
        mine = {a for a, (src, attr) in m.imports.items() if src in own or src.split(".")[0] in own or attr in own}
        for f in ast.walk(m.tree):
            if not isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef) or not f.name.startswith("test"):
                continue
            checks = [n for n in ast.walk(f) if (isinstance(n, ast.Assert) and any(
                isinstance(x, ast.Name | ast.Call) for x in ast.walk(n.test)))
                or (isinstance(n, ast.Call) and (dotted(n.func).endswith(".raises") or ".assert" in dotted(n.func)))]
            uses = any(isinstance(n, ast.Name) and n.id in mine for n in ast.walk(f))
            if checks and uses:
                good += 1
            else:
                empty.append((m.path, f.lineno, f"{f.name} never calls the app and checks the result" if not uses
                              else f"{f.name} checks nothing"))
    if not good:
        for path, line, why in empty[:5] or [("", 0, "There are no tests")]:
            p.add("QA-1", path, line, why)
    return good


def answer_cases(p: Project) -> int:
    seen = set()
    for path, text in p.files.items():
        if not re.search(r"(^|/)(evals?|cases)(/|[\w-]*\.)", path) or not path.endswith((".jsonl", ".json")):
            continue
        try:
            rows = [json.loads(x) for x in text.splitlines() if x.strip()] if path.endswith("l") else json.loads(text)
        except (ValueError, RecursionError):
            continue
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and row.get("input") and row.get("expected") not in (None, ""):
                seen.add(json.dumps(row["input"], sort_keys=True))
    if len(seen) < EVAL_CASES:
        p.add("QA-2", "", 0, f"{len(seen)} of {EVAL_CASES} real cases with the right answer written down")
    return len(seen)


def imported(p: Project) -> set[str]:
    """Top-level names of the libraries the app uses that are not its own files."""
    own = {m.name.split(".")[0] for m in p.modules} | {m.name.split(".")[-1] for m in p.modules}
    return {src.split(".")[0] for m in p.app for src, _ in m.imports.values() if src} - own


def libraries(p: Project):
    standard = set(sys.stdlib_module_names)
    strange = {n for n in imported(p) if n not in KNOWN | standard}
    for m in p.app:
        for node in ast.walk(m.tree):
            if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names):
                p.find("READ-2", m, node, f"import * from {node.module or 'a folder'} hides what is used. A person has to look")
            if isinstance(node, ast.Call) and (dotted(node.func) == "__import__" or dotted(node.func) == "getattr" and node.args
                                               and isinstance(node.args[0], ast.Name) and node.args[0].id in m.imports):
                p.find("READ-2", m, node, "The code picks what to call while it runs. A person has to look")
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
            for n in names:
                if n.split(".")[0] in strange or n in UNSEEN or n.split(".")[0] in UNSEEN:
                    p.find("READ-2", m, node, f"This checker does not know what {n} can do. A person has to look")


def pins(p: Project) -> str:
    outside = sorted(imported(p) - set(sys.stdlib_module_names))
    lists = [f for f in p.files if re.search(r"(^|/)requirements[\w-]*\.txt$", f)]
    if any(f.split("/")[-1] in {"uv.lock", "poetry.lock", "Pipfile.lock"} for f in p.files):
        return "a lock file"
    for path in lists:
        for i, line in enumerate(p.files[path].splitlines(), 1):
            line = line.split("#")[0].strip()
            if line and not line.startswith("-") and "==" not in line:
                p.add("OPS-1", path, i, f"{line} can change under the app without anyone deciding it")
    if outside and not lists:
        p.add("OPS-1", "", 0, f"No list of library versions. The app uses {', '.join(outside[:4])}")
    return "every library has an exact version" if outside else "only the standard library is used"


def scan(files: dict[str, str], approved_hosts: list[str]) -> dict:
    p = Project(files, approved_hosts)
    for path, text in files.items():
        for i, line in enumerate(text.splitlines(), 1):
            for hit in SECRET_VALUE.finditer(line):
                p.secrets.add(next((g for g in hit.groups()[::-1] if g), hit.group(0)))
                p.add("SEC-1", path, i, "A key or password is written in this file")
            for hit in SETTING.finditer(line) if not path.endswith((".py", "lock.json")) and (
                    SETTING_FILES.search(path) or path.rsplit(".", 1)[-1].lower() in CODE_FILES) else []:
                name, value = hit[1] or hit[4], hit[2] or hit[3] or hit[5]
                if is_secret_name(name) and looks_secret(value):
                    p.secrets.add(value)
                    p.add("SEC-1", path, i, f"{name} is written in this file")
    routes = sign_in(p)
    libraries(p)
    good_tests, cases, pinned = tests(p), answer_cases(p), pins(p)
    needed = {"AI-1": p.uses_model, "AI-2": p.uses_model, "QA-2": p.uses_model, "ACC-1": routes > 0,
              "OPS-3": bool(p.acts), "REL-1": p.timed + p.untimed > 0, "DATA-1": bool(p.hosts)}
    proof = {"SEC-1": "No key or password found", "SEC-2": "No way found from typed text to a command",
             "AI-1": "No way found from model text to a command", "ACC-1": f"{count(routes, 'page')} behind a sign-in that can refuse",
             "AI-2": "A person or a fixed list decides before anything changes" if p.acts else "No change made by the model was found",
             "DATA-1": "No personal data was seen going to a host that is not approved", "OPS-1": pinned.capitalize(),
             "REL-1": f"{count(p.timed, 'outside call')}, all with a time limit", "OPS-2": "No path to one person's computer",
             "READ-2": "Every library is one this checker knows", "OPS-3": "Every change leaves a log entry", "QA-1": f"{count(good_tests, 'test')} calling the app and checking the result",
             "QA-2": f"{cases} cases with the right answer written down"}

    by_line = {path: text.splitlines() for path, text in p.files.items()}

    def show(path: str, line: int) -> str:
        text = by_line.get(path, [])
        shown = text[line - 1].strip()[:200] if 0 < line <= len(text) else ""
        for s in sorted(p.secrets, key=len, reverse=True):
            shown = shown.replace(s, s[:2] + "…")
        return shown

    controls = {}
    for c in CODE_CONTROLS:
        findings = sorted(p.found[c].values(), key=lambda f: (f["file"], f["line"])) if needed.get(c, True) else []
        for f in findings:
            f["text"] = show(f["file"], f["line"])
            f["key"] = "|".join([c, f["file"], f["text"] or re.sub(r"\d+", "", f["message"])])
        if findings:
            state = "open"
        elif not p.app:
            state = "not read"
        else:
            state = "proven" if needed.get(c, True) else "not needed"
        controls[c] = {"state": state, "findings": findings, "proof": proof[c] if state == "proven" else ""}
    unread = p.unread if p.app or p.unread else [("", 0, "No source code was handed in")]
    if not p.app:
        for c in controls.values():
            if c["state"] != "open" or not c["findings"][0]["file"]:
                c.update(state="not read", findings=[])
    controls["READ-1"] = {"state": "open" if unread else "proven", "proof": "" if unread else f"{count(len(p.app), 'Python file')} read",
                          "findings": [{"file": f, "line": n, "message": w, "text": show(f, n), "key": f"READ-1|{f}|{w}"}
                                       for f, n, w in unread]}
    evidence = sorted(p.data.values(), key=lambda d: (d["level"] != "regulated", d["file"], d["line"]))
    level = evidence[0]["level"] if evidence else "none"
    with contextlib.suppress(StopIteration):
        level = next("regulated" for d in evidence if d["level"] == "regulated")
    return {"controls": controls, "data": {"level": level, "evidence": evidence},
            "acts": sorted(p.acts.values(), key=lambda a: (a["file"], a["line"])),
            "unattended": p.unattended, "hosts": sorted(p.hosts.values(), key=lambda h: h["host"]),
            "uses_model": p.uses_model, "pages": routes, "read": len(p.app)}
