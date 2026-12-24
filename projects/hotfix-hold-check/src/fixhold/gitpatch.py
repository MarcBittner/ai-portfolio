"""Writes the hotfix into the Git manifests the reader pasted, touching only the lines that change."""

import copy
import difflib

import yaml

from .bundle import _Loader, load_objects
from .commands import carry_out
from .errors import InputError
from .merge import merge_key, ref, uses_strategic_merge


class _CannotEdit(Exception):
    pass


def _key(node):
    return node.value if isinstance(node, yaml.ScalarNode) else None


def _value(node):
    loader = _Loader("")
    try:
        return loader.construct_document(copy.deepcopy(node))
    finally:
        loader.dispose()


def _end(node):
    """Where the content of a node ends; PyYAML's own mark runs on to the next token."""
    if isinstance(node, yaml.ScalarNode) or node.flow_style or not node.value:
        return node.end_mark.index
    last = node.value[-1]
    return _end(last[1] if isinstance(last, tuple) else last)


class _Editor:
    def __init__(self, text):
        self.text = text
        self.edits = []

    def _line_end(self, index):
        if index and self.text[index - 1] == "\n":
            index -= 1
        at = self.text.find("\n", index)
        return len(self.text) if at < 0 else at

    def _scalar(self, node, want):
        quoted = isinstance(node, yaml.ScalarNode) and node.style in ("'", '"') and isinstance(want, str)
        text = yaml.safe_dump(want, default_style='"' if quoted else None, default_flow_style=True, width=10**6)
        text = text.removesuffix("\n").removesuffix("\n...")
        if "\n" in text:
            raise _CannotEdit
        self.edits.append((node.start_mark.index, node.end_mark.index, text))

    def _insert(self, node, value):
        column = node.start_mark.column
        body = yaml.safe_dump(value, sort_keys=False, default_flow_style=False, width=10**6).rstrip("\n")
        at = self._line_end(_end(node))
        self.edits.append((at, at, "".join("\n" + " " * column + line for line in body.splitlines())))

    def _drop(self, start, end):
        line = self.text.rfind("\n", 0, start) + 1
        if self.text[line:start].strip():
            raise _CannotEdit
        self.edits.append((line, min(self._line_end(end) + 1, len(self.text)), ""))

    def edit(self, node, want, strategic, name=None):
        have = _value(node)
        if have == want and type(have) is type(want):
            return
        if isinstance(node, yaml.MappingNode) and isinstance(want, dict) and node.value and want:
            self._mapping(node, want, strategic)
        elif isinstance(node, yaml.SequenceNode) and isinstance(want, list) and node.value and want:
            self._sequence(node, have, want, strategic, name)
        elif isinstance(want, dict | list) or not isinstance(node, yaml.ScalarNode) or node.style in ("|", ">"):
            raise _CannotEdit
        else:
            self._scalar(node, want)

    def _mapping(self, node, want, strategic):
        for k, v in node.value:
            if _key(k) in want:
                self.edit(v, want[_key(k)], strategic, _key(k))
            elif node.flow_style:
                raise _CannotEdit
            else:
                self._drop(k.start_mark.index, _end(v))
        new = {k: v for k, v in want.items() if k not in {_key(k) for k, _ in node.value}}
        if new and node.flow_style:
            at = node.value[-1][1].end_mark.index
            body = yaml.safe_dump(new, sort_keys=False, default_flow_style=True, width=10**6).strip()[1:-1]
            self.edits.append((at, at, ", " + body))
        elif new:
            self._insert(node, new)

    def _sequence(self, node, have, want, strategic, name):
        key = merge_key(name, have + want, strategic)
        if not key:
            if not node.flow_style:
                raise _CannotEdit
            body = yaml.safe_dump(want, default_flow_style=True, width=10**6).strip()
            self.edits.append((node.start_mark.index, node.end_mark.index, body))
            return
        by = {i[key]: i for i in want}
        for item, value in zip(node.value, have, strict=True):
            if value[key] in by:
                self.edit(item, by[value[key]], strategic)
            else:
                raise _CannotEdit
        new = [i for i in want if i[key] not in {h[key] for h in have}]
        if new and node.flow_style:
            raise _CannotEdit
        if new:
            self._insert(node, new)

    def result(self):
        # From the end backwards, so that earlier positions stay valid.
        self.edits.sort(key=lambda e: e[0])
        text = self.text
        for start, end, new in self.edits[::-1]:
            text = text[:start] + new + text[end:]
        return text


def _documents(text):
    for node in yaml.compose_all(text, Loader=_Loader):
        if not isinstance(node, yaml.MappingNode):
            continue
        parts = {_key(k): v for k, v in node.value}
        if str(_key(parts.get("kind")) if "kind" in parts else "").endswith("List") and "items" in parts:
            yield from parts["items"].value
        else:
            yield node


def _ref_of(node):
    parts = {_key(k): v for k, v in node.value}
    names = {_key(k): _key(v) for k, v in parts["metadata"].value}
    api = _key(parts["apiVersion"])
    return api.split("/")[0] if "/" in api else "", _key(parts["kind"]), names["name"]


def write(text, before, want):
    """`text` with every object brought from `before` to `want`: (new text, whether the layout was kept)."""
    editor = _Editor(text)
    try:
        for node in _documents(text):
            key = _ref_of(node)
            if key not in want:
                raise _CannotEdit
            if want[key] != before[key]:
                editor.edit(node, want[key], uses_strategic_merge(want[key]))
        out = editor.result()
        if {ref(o): o for o in load_objects(out, "edited manifests")} == want:
            return out, True
    except (_CannotEdit, InputError):
        pass
    docs = [yaml.safe_dump(o, sort_keys=False, width=10**6) for o in want.values()]
    return "---\n".join(docs), False


def hotfix(git_text, before, steps, previous):
    """The fix as a change to Git: (objects, unified diff, layout kept). Raises when Git cannot hold it."""
    want = dict(before)
    for step in steps:
        if not step.only_acts:
            carry_out(step, want, previous, "Git manifests")
    if want == before:
        raise InputError("Git already declares exactly this")
    new, kept = write(git_text, before, want)
    old = git_text if kept else write_plain(before)
    diff = difflib.unified_diff(old.splitlines(), new.splitlines(), "a/manifests.yaml", "b/manifests.yaml", lineterm="")
    return want, "\n".join(diff), kept


def write_plain(objs):
    return "---\n".join(yaml.safe_dump(o, sort_keys=False, width=10**6) for o in objs.values())
