"""Rules a team keeps in one file beside its data: lastgood-rules.json.

{"ignore": ["exported_at"], "required": ["order_id"], "no_empty": ["email"]}
"""

import json

from lastgood.read import Unreadable, plural

FILE = "lastgood-rules.json"


def load(path=FILE):
    try:
        with open(path, encoding="utf-8") as f:
            rules = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise Unreadable(f"{path} cannot be read ({e})") from None
    ok = isinstance(rules, dict) and all(
        isinstance(v, list) and all(isinstance(x, str) for x in v) for v in rules.values()
    )
    if not ok or set(rules) - {"ignore", "required", "no_empty"}:
        raise Unreadable(f'{path} may only hold the lists "ignore", "required" and "no_empty"')
    return rules


class Part:
    def __init__(self, header, rules=None, **_):
        rules = rules or {}
        self.watch = {header.index(n): 0 for n in rules.get("no_empty", []) if n in header}
        self.header = header

    def row(self, n, cells):
        for i in self.watch:
            if not cells[i].strip():
                self.watch[i] += 1

    def finish(self, result):
        result["rule_empty"] = {self.header[i]: n for i, n in self.watch.items()}


def check(new, rules):
    names = [c["name"] for c in new["columns"]]
    found = [f'Team rule broken: column "{n}" is required and missing.' for n in rules.get("required", []) if n not in names]
    for name, n in new.get("rule_empty", {}).items():
        if n:
            verb = "is" if n == 1 else "are"
            found.append(f'Team rule broken: "{name}" must never be empty, {plural(n, "cell")} {verb}.')
    return found
