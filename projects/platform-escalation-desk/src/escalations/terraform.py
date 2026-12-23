"""The service definitions in infra/services.tf are the record the desk reads and edits."""
import difflib
import re

SETTINGS = ("cpu", "memory", "desired_count", "log_retention_days", "database_backup_days")
BLOCK = re.compile(r'^module "[^"]+" \{\n.*?^\}\n', re.MULTILINE | re.DOTALL)


def _block(source: str, service: str) -> re.Match:
    for m in BLOCK.finditer(source):
        if re.search(rf'^\s*name\s*=\s*"{re.escape(service)}"$', m.group(), re.MULTILINE):
            return m
    raise KeyError(service)


def services(source: str) -> dict[str, dict[str, int]]:
    found = {}
    for m in BLOCK.finditer(source):
        name = re.search(r'^\s*name\s*=\s*"([^"]+)"', m.group(), re.MULTILINE).group(1)
        found[name] = {k: int(re.search(rf"^\s*{k}\s*=\s*(-?\d+)", m.group(), re.MULTILINE).group(1))
                       for k in SETTINGS}
    return found


def change(source: str, service: str, setting: str, value: int) -> str:
    if setting not in SETTINGS:
        raise KeyError(setting)
    m = _block(source, service)
    block = re.sub(rf"^(\s*{setting}\s*=\s*)-?\d+", lambda g: g.group(1) + str(value), m.group(), flags=re.MULTILINE)
    return source[: m.start()] + block + source[m.end() :]


def diff(before: str, after: str) -> str:
    return "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                        "a/infra/services.tf", "b/infra/services.tf", n=2))
