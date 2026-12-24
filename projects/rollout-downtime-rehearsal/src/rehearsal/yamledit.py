"""Change single values in YAML text and leave comments, order and spacing alone,
so that the diff a reviewer sees holds the fix and nothing else."""

import copy

import yaml

from .manifests import BundleError, documents


class _Indented(yaml.SafeDumper):
    """Puts list items under their key the way hand-written manifests do."""

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def _flow(value) -> str:
    out = yaml.safe_dump(value, default_flow_style=True, sort_keys=False, width=100_000).strip()
    return out.removesuffix("...").strip()


def _block(value, column: int) -> str:
    out = yaml.dump(value, Dumper=_Indented, default_flow_style=False, sort_keys=False, width=100_000).rstrip("\n")
    return ("\n" + " " * column).join(out.split("\n"))


def _is_block(node) -> bool:
    return isinstance(node, yaml.CollectionNode) and not node.flow_style


def _is_null(node) -> bool:
    return isinstance(node, yaml.ScalarNode) and node.tag == "tag:yaml.org,2002:null"


def _end(text: str, node) -> int:
    """Index just after the last visible character of a node. Block nodes report a later mark."""
    if _is_block(node) and node.value:
        last = node.value[-1]
        if isinstance(last, tuple):
            return _end(text, last[0]) + 1 if _is_null(last[1]) and not last[1].value else _end(text, last[1])
        return _end(text, last)
    end = node.end_mark.index
    if isinstance(node, yaml.ScalarNode) and node.style in ("|", ">"):
        end = len(text[:end].rstrip())
    return end


def _insert_after(text: str, node, line: str) -> str:
    at = text.find("\n", _end(text, node))
    at = len(text) if at < 0 else at
    if text[at - 1 : at] == "\r":
        at -= 1
    return text[:at] + "\n" + line + text[at:]


def _child(node, key):
    if isinstance(node, yaml.MappingNode):
        for name, value in node.value:
            if name.value == key:
                return name, value
    if isinstance(node, yaml.SequenceNode) and isinstance(key, int) and key < len(node.value):
        return None, node.value[key]
    return None, None


def _nest(path: list, value):
    for key in reversed(path):
        value = [value] if key == "-" else {key: value}
    return value


def _put(target, path: list, value):
    key, rest = path[0], path[1:]
    if key == "-":
        return [*(target or []), value]
    if isinstance(key, int):
        target[key] = _put(target[key], rest, value) if rest else value
        return target
    if target is None:
        target = {}
    if not isinstance(target, dict):
        raise BundleError(f"{key} cannot be set here. Edit the text by hand.")
    target[key] = _put(target.get(key), rest, value) if rest else value
    return target


def set_value(text: str, index: int, path: list, value) -> str:
    """Set one value in document `index`. A last path element of "-" appends to a list."""
    node = list(yaml.compose_all(text, Loader=yaml.SafeLoader))[index]
    name = None
    for depth, key in enumerate(path):
        found_name, found = _child(node, key)
        if found is not None and not (_is_null(found) and path[depth + 1 :]):
            name, node = found_name, found
            continue
        rest = _nest(path[depth + 1 :], value)
        if found is not None:
            name, node, value = found_name, found, rest
            break
        if not isinstance(node, yaml.CollectionNode):
            raise BundleError(f"{key} cannot be set here. Edit the text by hand.")
        if node.flow_style or not node.value:
            whole = _put(yaml.safe_load(yaml.serialize(node)), path[depth:], value)
            return text[: node.start_mark.index] + _flow(whole) + text[node.end_mark.index :]
        column = node.start_mark.column
        entry = [value] if key == "-" else {key: rest}
        return _insert_after(text, node.value[-1] if key == "-" else node, " " * column + _block(entry, column))

    if _is_null(node) and name is not None:
        start = name.end_mark.index + 1
        rendered = " " + _flow(value)
        return text[:start] + rendered + text[max(start, node.end_mark.index) :]
    start, end = node.start_mark.index, _end(text, node)
    if _is_block(node) and isinstance(value, (dict, list)) and value:
        return text[:start] + _block(value, node.start_mark.column) + text[end:]
    if _is_block(node):
        start = name.end_mark.index + 1 if name is not None else start
        return text[:start] + " " + _flow(value) + text[end:]
    return text[:start] + _flow(value) + text[end:]


def apply_edits(text: str, edits: list[tuple[int, list, object]]) -> str:
    """Apply edits one by one, and check that the new text means exactly the old one plus the edits."""
    for index, path, value in edits:
        expected = copy.deepcopy(documents(text))
        expected[index] = _put(expected[index], path, copy.deepcopy(value))
        text = set_value(text, index, path, value)
        if documents(text) != expected:
            raise BundleError(f"{'.'.join(map(str, path))} could not be changed safely. Edit the text by hand.")
    return text
