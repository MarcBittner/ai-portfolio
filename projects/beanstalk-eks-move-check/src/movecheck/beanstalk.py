"""Reads a Beanstalk application's files and keeps the file and line of every entry."""

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

SAMPLES = Path(__file__).parent / "samples"
ENV = "aws:elasticbeanstalk:application:environment"
RDS = "aws:rds:dbinstance"
SECRET_NAME = re.compile(r"(password|apikey|secret|signingkey|token)$", re.IGNORECASE)
MASK = "********"


@dataclass
class Setting:
    group: str
    name: str
    value: str
    file: str
    line: int
    text: str
    also: list = field(default_factory=list)

    @property
    def secret(self):
        return bool(SECRET_NAME.search(self.name))


@dataclass
class Config:
    files: dict
    settings: list

    def find(self, group, name):
        return next((s for s in self.settings if (s.group, s.name) == (group, name)), None)

    def group(self, group):
        return [s for s in self.settings if s.group == group]

    def secrets(self):
        return [s for s in self.settings if s.secret]

    def masked(self, text):
        for s in self.secrets():
            text = text.replace(s.value, MASK)
        return text


class BrokenFile(Exception):
    def __init__(self, file, line, problem):
        super().__init__(f"{file} line {line}: {problem}")
        self.file, self.line, self.problem = file, line, problem


def read_files(folder):
    folder = Path(folder)
    paths = [folder / "saved-config.cfg.yml", *sorted((folder / ".ebextensions").glob("*.config")),
             *sorted((folder / ".platform").rglob("*.conf"))]
    return {p.relative_to(folder).as_posix(): p.read_text() for p in paths}


def _items(node):
    return [(k.value, k, v) for k, v in node.value] if isinstance(node, yaml.MappingNode) else []


def _plain(node):
    if isinstance(node, yaml.ScalarNode):
        return node.value
    if isinstance(node, yaml.SequenceNode):
        return ", ".join(_plain(n) for n in node.value)
    return "; ".join(f"{k}: {_plain(v)}" for k, _, v in _items(node))


def _entries(name, text):
    """(group, name, value, line) for everything one file declares."""
    lines = text.splitlines()
    if name.endswith(".conf"):
        for number, line in enumerate(lines, 1):
            directive = line.strip().rstrip(";")
            if directive and not directive.startswith("#"):
                key, _, value = directive.partition(" ")
                yield "nginx", key, value.strip(), number
        return
    try:
        root = yaml.compose(text, Loader=yaml.SafeLoader)
    except yaml.MarkedYAMLError as error:
        mark = error.problem_mark or error.context_mark
        raise BrokenFile(name, mark.line + 1, error.problem) from None

    def options(node):
        if isinstance(node, yaml.SequenceNode):
            for item in node.value:
                values = {k: v for k, _, v in _items(item)}
                if "namespace" in values and "option_name" in values:
                    value = values.get("value")
                    yield (_plain(values["namespace"]), _plain(values["option_name"]),
                           _plain(value) if value else "", (value or item).start_mark.line + 1)
                else:
                    yield "option_settings", _plain(item), "", item.start_mark.line + 1
        else:
            for namespace, _, body in _items(node):
                for option, key, value in _items(body):
                    yield namespace, option, _plain(value), key.start_mark.line + 1

    for top, key, value in _items(root):
        if top in ("option_settings", "OptionSettings"):
            yield from options(value)
        elif top == "AWSConfigurationTemplateVersion":
            continue
        elif _items(value):
            for child, child_key, body in _items(value):
                inner = {k: v for k, _, v in _items(body)}
                key_of = {"commands": "command", "container_commands": "command",
                          "Resources": "Type", "files": "content"}.get(top)
                line = child_key.start_mark.line + 1
                if key_of in inner:
                    # Point at the line that says what the entry does, not only at its name.
                    node = inner[key_of]
                    line = node.start_mark.line + (2 if getattr(node, "style", None) == "|" else 1)
                    shown = _plain(node).strip()
                else:
                    shown = _plain(body)
                yield top, child, shown, line
        else:
            yield top, top, _plain(value), key.start_mark.line + 1


def load(source):
    """Settings in force. A saved configuration outranks .ebextensions; of two such files the later wins."""
    files = source if isinstance(source, dict) else read_files(source)
    found = {}
    order = sorted(files, key=lambda n: (n == "saved-config.cfg.yml", n))
    for name in order:
        lines = files[name].splitlines()
        for group, option, value, line in _entries(name, files[name]):
            setting = Setting(group, option, value, name, line, lines[line - 1].strip())
            before = found.get((group, option))
            if before:
                setting.also = [*before.also, {"file": before.file, "line": before.line, "text": before.text}]
            found[(group, option)] = setting
    return Config(files, list(found.values()))
