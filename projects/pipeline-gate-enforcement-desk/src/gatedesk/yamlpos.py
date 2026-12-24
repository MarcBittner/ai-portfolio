"""YAML that remembers its line numbers, read the way CI systems read it."""

import yaml

from .errors import ReadError

MOST_NODES = 20_000


class Map(dict):
    def __init__(self, line: int):
        super().__init__()
        self.line = line
        self.key_lines: dict = {}

    def at(self, key) -> int:
        return self.key_lines.get(key, self.line)


class Seq(list):
    def __init__(self, line: int):
        super().__init__()
        self.line = line


class Text(str):
    """A string with the line its first character stands on, and whether later lines map one to one."""

    line: int = 1
    literal: bool = False


class Reference(list):
    """GitLab's !reference [job, key]."""


class _Loader(yaml.SafeLoader):
    pass


# YAML 1.1 reads the key "on" as true. The CI systems do not, so only true and false are booleans here.
_Loader.yaml_implicit_resolvers = {
    letter: [(tag, rule) for tag, rule in rules if tag != "tag:yaml.org,2002:bool"]
    for letter, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver("tag:yaml.org,2002:bool", __import__("re").compile(r"^(true|True|TRUE|false|False|FALSE)$"),
                              list("tTfF"))  # fmt: skip


class _Builder:
    def __init__(self, loader: _Loader):
        self.loader = loader
        self.made = 0

    def build(self, node):
        self.made += 1
        if self.made > MOST_NODES:
            raise ReadError(f"The file has more than {MOST_NODES:,} values after its anchors are filled in.")
        line = node.start_mark.line + 1
        if isinstance(node, yaml.MappingNode):
            found = Map(line)
            merged = []
            for key_node, value_node in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    value = self.build(value_node)
                    merged += value if isinstance(value, list) else [value]
                    continue
                key = self.build(key_node)
                if isinstance(key, (dict, list)):
                    raise ReadError("A key must be a plain word.", line)
                if isinstance(key, Text):
                    key = str(key)
                found[key] = self.build(value_node)
                found.key_lines[key] = key_node.start_mark.line + 1
            for other in merged:
                if isinstance(other, Map):
                    for key, value in other.items():
                        if key not in found:
                            found[key] = value
                            found.key_lines[key] = other.at(key)
            return found
        if isinstance(node, yaml.SequenceNode):
            items = [self.build(item) for item in node.value]
            if node.tag == "!reference":
                return Reference(items)
            found = Seq(line)
            found.extend(items)
            return found
        if node.tag in ("tag:yaml.org,2002:int", "tag:yaml.org,2002:float", "tag:yaml.org,2002:bool",
                        "tag:yaml.org,2002:null"):  # fmt: skip
            try:
                return self.loader.construct_object(node)
            except (ValueError, OverflowError):
                pass
        text = Text(node.value)
        text.line = line + 1 if node.style in ("|", ">") else line
        text.literal = node.style == "|"
        return text


def load(text: str) -> Map:
    try:
        loader = _Loader(text)
        try:
            node = loader.get_single_node()
            found = _Builder(loader).build(node) if node is not None else None
        finally:
            loader.dispose()
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        problem = getattr(error, "problem", None) or "it is not valid YAML"
        raise ReadError(f"Cannot read the YAML: {problem}.", mark.line + 1 if mark else None) from error
    if not isinstance(found, Map):
        raise ReadError("This is no pipeline file the tool can read. It is empty, or it has no keys and values.")
    return found


def listed(value) -> list:
    """One value or many, as a list."""
    if value is None:
        return []
    return list(value) if isinstance(value, list) else [value]
