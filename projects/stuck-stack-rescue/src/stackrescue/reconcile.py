"""Bring a template back in line with what runs after resources were skipped."""
import copy
import difflib
import json
import re

import yaml

from . import template
from .errors import InputError

SECTIONS = ("Parameters", "Mappings", "Conditions", "Resources")


def rename_tree(node, old: str, new: str, top: bool = False):
    """Rename a logical ID in every reference; `top` is a resource body, where DependsOn counts."""
    if isinstance(node, list):
        return [rename_tree(n, old, new) for n in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        if key == "Ref" and value == old:
            value = new
        elif key == "Fn::GetAtt" and isinstance(value, list) and value and value[0] == old:
            value = [new, *value[1:]]
        elif key == "Fn::GetAtt" and isinstance(value, str) and value.split(".")[0] == old:
            value = new + value[len(old):]
        elif key == "Fn::Sub":
            value = _rename_sub(value, old, new)
        elif key == "DependsOn" and top:
            value = new if value == old else [new if v == old else v for v in value] if isinstance(value, list) else value
        else:
            value = rename_tree(value, old, new)
        out[key] = value
    return out


def _rename_sub(value, old, new):
    def text(s):
        return re.sub(r"\$\{" + old + r"(?=[.}])", "${" + new, s) if isinstance(s, str) else s

    if isinstance(value, list) and len(value) == 2:
        return [text(value[0]), rename_tree(value[1], old, new)]
    return text(value)


def rename_everywhere(tree: dict, old: str, new: str) -> dict:
    out = {}
    for section, body in tree.items():
        if section == "Resources":
            out[section] = {new if k == old else k: rename_tree(v, old, new, True) for k, v in body.items()}
        else:
            out[section] = rename_tree(body, old, new)
    return out


def copies_needed(before: dict, attempted: dict, skipped: list[str], replaced: set[str]) -> list[tuple[str, str]]:
    """What has to come over from the attempted template so that the skipped resources match and still resolve."""
    wanted = [("Resources", s) for s in skipped]
    at = 0
    while at < len(wanted):
        section, name = wanted[at]
        at += 1
        body = attempted.get(section, {}).get(name)
        for ref in _names(body):
            for other in SECTIONS:
                if ref not in attempted.get(other, {}) or (other, ref) in wanted:
                    continue
                if ref not in before.get(other, {}) or (other == "Resources" and ref in replaced):
                    wanted.append((other, ref))
    return [(s, n) for s, n in wanted if before.get(s, {}).get(n) != attempted.get(s, {}).get(n)]


def _names(body) -> set[str]:
    names = template.references(body)

    def walk(node):
        if isinstance(node, list):
            for n in node:
                walk(n)
        elif isinstance(node, dict):
            for key, value in node.items():
                if key == "Condition" and isinstance(value, str):
                    names.add(value)
                elif key in ("Fn::FindInMap", "Fn::If") and isinstance(value, list) and value and isinstance(value[0], str):
                    names.add(value[0])
                walk(value)

    walk(body)
    return names


def build(before_text: str, attempted_text: str, copies: list[tuple[str, str]], renames: dict[str, str]) -> str | None:
    """The patched text, or None when it cannot be written without a risk of getting it wrong."""
    expected = copy.deepcopy(template.parse(before_text))
    attempted = template.parse(attempted_text) if copies else {}
    for section, name in copies:
        expected.setdefault(section, {})[name] = attempted[section][name]
    for old, new in renames.items():
        expected = rename_everywhere(expected, old, new)
    try:
        if before_text.lstrip().startswith("{"):
            text = _json(before_text, attempted_text, copies, renames)
        else:
            text = _yaml(before_text, attempted_text, copies, renames)
        return text if text is not None and template.parse(text) == expected else None
    except (InputError, ValueError, KeyError, IndexError):
        return None


def _json(before_text, attempted_text, copies, renames) -> str:
    tree = json.loads(before_text)
    source = json.loads(attempted_text) if copies else {}
    for section, name in copies:
        tree.setdefault(section, {})[name] = source[section][name]
    for old, new in renames.items():
        tree = rename_everywhere(tree, old, new)
    return json.dumps(tree, indent=2) + "\n"


def _block(text: str, section: str, name: str | None, node: yaml.Node | None = None) -> tuple[int, int, int] | None:
    """First line, end line and indent of one entry (or of a whole section) in block-style YAML."""
    node = node or template.compose(text)
    for part in (section, name):
        if part is None:
            break
        if not isinstance(node, yaml.MappingNode) or node.flow_style:
            return None
        found = next(((k, v) for k, v in node.value if k.value == part), None)
        if found is None:
            return None
        key, node = found
    lines, start, indent = text.splitlines(), key.start_mark.line, key.start_mark.column
    end = last = start + 1
    while end < len(lines):
        body = lines[end].strip()
        if body and not body.startswith("#"):
            if len(lines[end]) - len(lines[end].lstrip()) <= indent:
                break
            last = end + 1
        end += 1
    return start, last, indent


def _yaml(before_text, attempted_text, copies, renames) -> str | None:
    text = before_text.replace("\r\n", "\n")
    source = attempted_text.replace("\r\n", "\n")
    old_tree, new_tree = template.compose(text), template.compose(source) if copies else None
    source_lines, lines, swaps, added = source.splitlines(), text.splitlines(), [], {}
    for section, name in copies:
        taken = _block(source, section, name, new_tree)
        if taken is None:
            return None
        block = [line[taken[2]:] if line.strip() else "" for line in source_lines[taken[0]:taken[1]]]
        target = _block(text, section, name, old_tree)
        if target:
            swaps.append((*target, block))
        else:
            added.setdefault(section, []).extend(block)
    # From the bottom up, so the line numbers above stay right.
    for start, end, indent, block in sorted(swaps, reverse=True):
        lines[start:end] = [" " * indent + line if line else "" for line in block]
    for section, block in added.items():
        whole = _block("\n".join(lines) + "\n", section, None)
        if whole is None:
            lines += ["", f"{section}:"]
            end, indent = len(lines), 2
        else:
            end = whole[1]
            first = next(line for line in lines[whole[0] + 1:end] if line.strip() and line.strip()[0] != "#")
            indent = len(first) - len(first.lstrip())
        lines[end:end] = [" " * indent + line if line else "" for line in block]
    if copies:
        text = "\n".join(lines) + "\n"
    for old, new in renames.items():
        place = _block(text, "Resources", old)
        if place is None:
            return None
        lines = text.splitlines()
        lines[place[0]] = lines[place[0]].replace(old, new, 1)
        text = "\n".join(lines) + "\n"
        quote = "[\"']?"
        text = re.sub(rf"((?:!Ref|Ref:|!GetAtt|Fn::GetAtt:|DependsOn:)\s+(?:\[\s*)?{quote}){old}\b", rf"\g<1>{new}", text)
        text = re.sub(rf"(?m)^(\s*-\s+{quote}){old}({quote}\s*)$", rf"\g<1>{new}\g<2>", text)
        text = re.sub(r"\$\{" + old + r"(?=[.}])", "${" + new, text)
    return text


def diff(old: str, new: str, name: str) -> str:
    return "\n".join(difflib.unified_diff(old.splitlines(), new.splitlines(), f"{name} (in the pipeline)",
                                          f"{name} (matches what runs)", lineterm="", n=2))
