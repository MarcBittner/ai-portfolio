"""Files to modules, and names to what they stand for. Nothing is imported: only parsed."""

import ast
import sys
import warnings

from .known import JUDGED
from .values import Class, Ext, Func, Module, ModuleValue, Unknown


class Project:
    def __init__(self, files: dict[str, str]):
        self.modules: dict[str, Module] = {}
        self.unreadable: list[dict] = []
        self.method_names: set[str] = set()
        for path, text in sorted(files.items()):
            path = path.replace("\\", "/").removeprefix("./")
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    tree = ast.parse(text, path)
            except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
                line = getattr(error, "lineno", None) or 0
                self.unreadable.append({"file": path, "line": line, "why": str(getattr(error, "msg", error))[:120]})
                continue
            name = path.removesuffix(".py").replace("/", ".")
            is_package = name == "__init__" or name.endswith(".__init__")
            name = name.removesuffix("__init__").rstrip(".")
            package = name if is_package else name.rpartition(".")[0]
            self.modules[name] = Module(name, path, tree, package)
        self.packages = {m.name for m in self.modules.values() if m.path.endswith("__init__.py")}
        self.by_tail: dict[str, list[Module]] = {}
        for module in self.modules.values():
            parts = module.name.split(".")
            for start in range(len(parts)):
                self.by_tail.setdefault(".".join(parts[start:]), []).append(module)
            self._collect(module, module.tree.body, module.names)
            for node in ast.walk(module.tree):
                if isinstance(node, ast.ClassDef):
                    self.method_names |= {n.name for n in node.body
                                          if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)}

    def _collect(self, module: Module, body: list, names: dict) -> None:
        for node in body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                names[node.name] = node
            elif isinstance(node, ast.Import | ast.ImportFrom):
                for alias in node.names:
                    names[alias.asname or alias.name.split(".")[0]] = (node, alias)
                    if alias.name == "*":
                        names.setdefault("*", []).append(node)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        names[target.id] = node
                    elif isinstance(target, ast.Tuple):
                        names.update({t.id: ast.Constant(...) for t in target.elts if isinstance(t, ast.Name)})
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
                names[node.target.id] = node
            elif isinstance(node, ast.If | ast.Try | ast.With):
                for part in ("body", "orelse", "finalbody"):
                    self._collect(module, getattr(node, part, []), names)
                for handler in getattr(node, "handlers", []):
                    inner: dict = {}
                    self._collect(module, handler.body, inner)
                    for key, value in inner.items():
                        names.setdefault(key, value)

    def find(self, name: str, near: Module) -> Module | None:
        """The module an absolute import means, for whichever folder the project is started from."""
        best, score = None, -1000
        first, _, rest = name.partition(".")
        a_library = first in JUDGED | sys.stdlib_module_names
        for module in self.by_tail.get(name, []):
            root = module.name.removesuffix(name).rstrip(".")
            if root and a_library:
                continue
            common = -100 if root in self.packages else 0
            for a, b in zip(module.name.split("."), near.name.split("."), strict=False):
                if a != b:
                    break
                common += 1
            if common > score:
                best, score = module, common
        if best is None and rest and not a_library and not self._has_folder(first):
            # The inside of the package was sent without its folder: `app.deps` is then `deps`.
            return self.modules.get(rest)
        return best

    def _has_folder(self, name: str) -> bool:
        return any(name in module.name.split(".") for module in self.modules.values())

    def import_target(self, module: Module, node: ast.Import | ast.ImportFrom, alias: ast.alias):
        if isinstance(node, ast.Import):
            wanted = alias.name if alias.asname else alias.name.split(".")[0]
            found = self.find(wanted, module)
            if found is None and any(t.startswith(alias.name.split(".")[0] + ".") for t in self.by_tail):
                real = self.find(alias.name, module)
                if real is not None:
                    top = real.name.removesuffix(alias.name) + wanted
                    return ModuleValue(Module(top, real.path, ast.Module([], []), top))
            return ModuleValue(found) if found else Ext(wanted)
        base = node.module or ""
        if node.level:
            parts = module.package.split(".") if module.package else []
            parts = parts[:len(parts) - (node.level - 1)]
            base = ".".join([*parts, base] if base else parts)
            origin = self.modules.get(base)
            child = self.modules.get(f"{base}.{alias.name}" if base else alias.name)
        else:
            origin = self.find(base, module)
            child = self.find(f"{base}.{alias.name}", module)
        if origin is not None and alias.name in origin.names:
            return origin, alias.name
        if child is not None:
            return ModuleValue(child)
        if origin is not None or node.level:
            return Unknown(f"{alias.name} is not in the files that were sent", strong=True)
        return Ext(f"{base}.{alias.name}")

    def lookup(self, module: Module, name: str, evaluate):
        """The value of a name at the top of a module. `evaluate` reads an expression in that module."""
        if name in module.cache:
            return module.cache[name]
        if name in module.busy:
            return Unknown()
        module.busy.add(name)
        try:
            value = self._lookup(module, name, evaluate)
        finally:
            module.busy.discard(name)
        module.cache[name] = value
        return value

    def _lookup(self, module: Module, name: str, evaluate):
        entry = module.names.get(name)
        if entry is None:
            for node in module.names.get("*", []):
                source = self.import_target(module, node, ast.alias(name))
                if isinstance(source, tuple):
                    return self.lookup(source[0], source[1], evaluate)
            child = self.modules.get(f"{module.name}.{name}")
            return ModuleValue(child) if child else None
        if isinstance(entry, tuple):
            target = self.import_target(module, *entry)
            return self.lookup(target[0], target[1], evaluate) if isinstance(target, tuple) else target
        if isinstance(entry, ast.ClassDef):
            return Class(entry, module)
        if isinstance(entry, ast.FunctionDef | ast.AsyncFunctionDef):
            return Func(entry, module, entry.name)
        if isinstance(entry, ast.Assign | ast.AnnAssign):
            return evaluate(entry.value, module)
        return Unknown()
