"""Terraform plan JSON and pipeline YAML, reduced to what the standards read."""

import json

import yaml

MAX_BYTES = 500_000


class InputError(ValueError):
    pass


def parse_plan(text: str) -> list[dict]:
    """Resources from `terraform show -json <planfile>`, including child modules."""
    try:
        doc = json.loads(text)
        root = doc["planned_values"]["root_module"]
        found: list[dict] = []
        stack = [root]
        while stack:
            module = stack.pop()
            stack.extend(module.get("child_modules", []))
            for r in module.get("resources", []):
                found.append({"address": r["address"], "type": r["type"], "values": r.get("values") or {}})
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as exc:
        raise InputError("Not a Terraform plan in JSON. Run: terraform show -json plan.out") from exc
    if not found:
        raise InputError("The plan contains no resources.")
    return sorted(found, key=lambda r: r["address"])


def _walk_steps(node, found: list[dict]) -> None:
    if isinstance(node, dict):
        if any(k in node for k in ("script", "bash", "pwsh", "powershell", "task")):
            found.append(node)
        for value in node.values():
            _walk_steps(value, found)
    elif isinstance(node, list):
        for value in node:
            _walk_steps(value, found)


def _walk_jobs(node, found: list[dict]) -> None:
    if isinstance(node, dict):
        if "job" in node or "deployment" in node:
            found.append(node)
        for value in node.values():
            _walk_jobs(value, found)
    elif isinstance(node, list):
        for value in node:
            _walk_jobs(value, found)


def parse_pipeline(text: str) -> dict:
    """Jobs, script lines and variables from an Azure Pipelines YAML file."""
    try:
        doc = yaml.safe_load(text)
        if not isinstance(doc, dict) or not any(k in doc for k in ("stages", "jobs", "steps")):
            raise InputError("Not an Azure Pipelines file: expected stages, jobs or steps.")
        steps: list[dict] = []
        jobs: list[dict] = []
        _walk_steps(doc, steps)
        _walk_jobs(doc, jobs)
    except (yaml.YAMLError, RecursionError) as exc:
        raise InputError("The pipeline file is not valid YAML.") from exc
    lines: list[str] = []
    for step in steps:
        for key in ("script", "bash", "pwsh", "powershell"):
            if key in step:
                lines.extend(str(step[key]).splitlines())
        if "task" in step:
            inputs = step.get("inputs") or {}
            lines.append(f"{step['task']} {inputs.get('command', '')} {inputs.get('commandOptions', '')}")
    variables = doc.get("variables") or {}
    if isinstance(variables, list):
        variables = {v.get("name"): v.get("value") for v in variables if isinstance(v, dict) and "name" in v}
    return {"jobs": jobs, "lines": lines, "variables": variables if isinstance(variables, dict) else {}}
