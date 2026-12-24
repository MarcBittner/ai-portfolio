"""What an expression can stand for while the walker reads the code."""

import ast
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Module:
    name: str
    path: str
    tree: ast.Module
    package: str
    names: dict[str, Any] = field(default_factory=dict)
    cache: dict[str, Any] = field(default_factory=dict)
    busy: set[str] = field(default_factory=set)


@dataclass
class Unknown:
    """Strong means: a call on it is a gap to report, not a method of some plain value."""
    why: str = ""
    strong: bool = False


@dataclass
class Ext:
    name: str


@dataclass
class ModuleValue:
    module: Module


@dataclass
class Func:
    node: Any
    module: Module
    qualname: str
    bound: Any = None
    closure: dict | None = None
    raw: bool = False

    @property
    def is_async(self) -> bool:
        return isinstance(self.node, ast.AsyncFunctionDef)


@dataclass
class Class:
    node: ast.ClassDef
    module: Module


@dataclass
class Instance:
    cls: Class
    args: list
    kwargs: dict
    attrs: dict = field(default_factory=dict)
    ready: bool = False


@dataclass
class Lib:
    """An object made by a library, with what matters about how it was made."""
    ctor: str
    args: list = field(default_factory=list)
    kwargs: dict = field(default_factory=dict)


@dataclass
class LibMethod:
    owner: Any
    name: str


@dataclass
class Partial:
    fn: Any
    args: list
    kwargs: dict


@dataclass
class DbSession:
    sync: bool = True
    closed: bool = False


@dataclass
class Text:
    """A string, or the part of it that is known. `host` is the address it leads to."""
    text: str = ""
    host: str = ""


@dataclass
class Const:
    value: Any


@dataclass
class Table:
    """A dict or list written out in the code."""
    items: list


@dataclass
class Stop(Exception):
    reason: str
