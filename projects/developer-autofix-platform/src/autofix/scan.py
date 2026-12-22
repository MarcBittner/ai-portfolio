"""The checks re-run on every drafted fix."""

import ast
import re

from .data import ADVISORIES


def _version(text):
    return tuple(int(p) for p in text.split("."))


def _calls(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            yield node, ast.unparse(node.func)


def scan(path: str, code: str) -> set[str]:
    found = set()
    if path.endswith(".py"):
        for node, name in _calls(ast.parse(code)):
            if name.endswith(".execute") and len(node.args) == 1 and not isinstance(node.args[0], ast.Constant):
                found.add("sql-injection")
            if name == "yaml.load" and not any("Safe" in ast.unparse(k.value) for k in node.keywords):
                found.add("unsafe-yaml-load")
            if any(k.arg == "shell" and getattr(k.value, "value", None) is True for k in node.keywords):
                found.add("shell-injection")
    elif path == "requirements.txt":
        for name, version in re.findall(r"^([\w-]+)==([\d.]+)", code, re.MULTILINE):
            if name in ADVISORIES and _version(version) < _version(ADVISORIES[name]["fixed"]):
                found.add("vulnerable-dependency")
    elif path.endswith(".tf"):
        if re.search(r'acl\s*=\s*"public', code):
            found.add("public-bucket")
    elif path == "Dockerfile":
        users = re.findall(r"^USER\s+(\S+)", code, re.MULTILINE)
        if not users or users[-1] in ("root", "0"):
            found.add("runs-as-root")
    return found
