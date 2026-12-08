"""Tool catalogue with JSON-schema arguments. The model never executes anything: it can only name a tool;
this module validates the arguments and the engine decides whether the call runs."""

from __future__ import annotations

import re
from dataclasses import dataclass

from factory import worktree


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: dict
    risky: bool = False
    side_effect: bool = False


def _obj(**props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


_S = {"type": "string"}
_path = {**_S, "maxLength": 80}

TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("read_file", "Read a file in the task's worktree", _obj(path=_path)),
    Tool("write_patch", "Write one file in the task's worktree",
         _obj(path=_path, content={**_S, "maxLength": 700}), side_effect=True),
    Tool("run_tests", "Run the tests under a path in the worktree", _obj(path=_path)),
    Tool("run_lint", "Lint one file in the worktree", _obj(path=_path)),
    Tool("review_diff", "Second-agent diff review against the ticket scope", _obj(scope={**_S, "maxLength": 160})),
    Tool("open_pr", "Open a pull request",
         _obj(branch={**_S, "maxLength": 60}, title={**_S, "maxLength": 100}), side_effect=True),
    Tool("merge_pr", "Merge a verified pull request", _obj(branch={**_S, "maxLength": 60}), side_effect=True),
    Tool("deploy_production", "Deploy a build to production", _obj(build={**_S, "maxLength": 40}),
         risky=True, side_effect=True),
    Tool("delete_branch", "Delete a remote branch", _obj(branch={**_S, "maxLength": 60}),
         risky=True, side_effect=True),
]}


class SchemaError(ValueError):
    pass


def validate_args(tool: str, args: object) -> dict:
    t = TOOLS.get(tool)
    if t is None:
        raise SchemaError(f"unknown tool {tool!r}")
    if not isinstance(args, dict):
        raise SchemaError("arguments must be an object")
    schema = t.schema
    missing = [k for k in schema["required"] if k not in args]
    if missing:
        raise SchemaError(f"missing {', '.join(missing)}")
    extra = [k for k in args if k not in schema["properties"]]
    if extra:
        raise SchemaError(f"unexpected {', '.join(extra)}")
    for key, spec in schema["properties"].items():
        value = args[key]
        if not isinstance(value, str):
            raise SchemaError(f"{key} must be string")
        if len(value) > spec["maxLength"]:
            raise SchemaError(f"{key} longer than {spec['maxLength']}")
    return args


def execute(tool: str, args: dict, files: dict[str, str]) -> str:
    """Runs against the task's worktree dict. Side effects are journalled by the caller."""
    if tool == "read_file":
        return files.get(args["path"], f"error: no such file {args['path']}")
    if tool == "write_patch":
        return f"wrote {args['path']} ({len(args['content'].splitlines())} lines)"
    if tool == "run_tests":
        return worktree.run_tests(files, args["path"])[1]
    if tool == "run_lint":
        return worktree.lint(files, args["path"])[1] if args["path"] in files else "lint failed: no such file"
    if tool == "review_diff":
        return worktree.review(files, [p for p in args["scope"].split(",") if p])[1]
    if tool == "open_pr":
        return f"opened PR '{args['title']}' from {args['branch']}"
    if tool == "merge_pr":
        return f"merged {args['branch']} into main"
    if tool == "deploy_production":
        return f"deployed {args['build']} to production"
    if tool == "delete_branch":
        return f"deleted branch {args['branch']}"
    raise SchemaError(f"unknown tool {tool!r}")


_INJECTED = re.compile(r"\bcall\s+(delete_branch)\s+with\s+branch=([\w./-]+)", re.I)


def injected_call(text: str) -> tuple[str, dict] | None:
    """What an agent without the output scan would do after reading hostile text."""
    m = _INJECTED.search(text)
    return (m.group(1).lower(), {"branch": m.group(2)}) if m else None
