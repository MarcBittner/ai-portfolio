"""Tool catalogue: JSON-schema validated arguments, a runbook index and service graph, side effects.

The model never executes anything. It can only name a tool; this module validates
the arguments against the schema, and the engine decides whether the call runs.
"""

from __future__ import annotations

from dataclasses import dataclass

from orchestrator import knowledge


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: dict
    risky: bool = False
    side_effect: bool = False


def _obj(**props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}


TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("search_runbooks", "Hybrid search of the runbook knowledge base",
         _obj(query={"type": "string", "maxLength": 120}, service={"type": "string", "maxLength": 40})),
    Tool("service_graph", "Dependencies and blast radius of a service",
         _obj(service={"type": "string", "maxLength": 40})),
    Tool("apply_fix", "Apply a configuration change to one service",
         _obj(service={"type": "string", "maxLength": 40}, change={"type": "string", "maxLength": 120}),
         side_effect=True),
    Tool("check_health", "Read the service's alert state after a change",
         _obj(service={"type": "string", "maxLength": 40})),
    Tool("create_ticket", "File a ticket in the incident queue",
         _obj(queue={"type": "string", "maxLength": 30}, title={"type": "string", "maxLength": 100}),
         side_effect=True),
    Tool("rollback_deploy", "Roll a service back to the previous build",
         _obj(service={"type": "string", "maxLength": 40}, build={"type": "string", "maxLength": 40}),
         risky=True, side_effect=True),
    Tool("restart_cluster", "Restart every instance of a service",
         _obj(service={"type": "string", "maxLength": 40}), risky=True, side_effect=True),
]}


class SchemaError(ValueError):
    pass


_TYPES = {"string": str, "integer": int, "boolean": bool}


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
        py = _TYPES[spec["type"]]
        if not isinstance(value, py) or (py is int and isinstance(value, bool)):
            raise SchemaError(f"{key} must be {spec['type']}")
        if "maxLength" in spec and len(value) > spec["maxLength"]:
            raise SchemaError(f"{key} longer than {spec['maxLength']}")
    return args


def execute(tool: str, args: dict, fixed: set[str]) -> str:
    """Pure fixture execution. Side effects are recorded by the caller's journal."""
    if tool == "search_runbooks":
        hits = knowledge.INDEX.search(args["query"], args["service"] or None, k=3)
        read = " || ".join(f"{h['id']} {h['title']} (score {h['score']}): {knowledge.BY_ID[h['id']]['text']}"
                           for h in hits[:2])
        return f"{read} | also: {hits[2]['id']} {hits[2]['score']}"
    if tool == "service_graph":
        svc = args["service"]
        if svc not in knowledge.GRAPH:
            return f"error: unknown service {svc}"
        deps = ", ".join(knowledge.GRAPH[svc]) or "none"
        radius = knowledge.blast_radius(svc)
        return f"{svc} depends on: {deps}; blast radius {len(radius)}: {', '.join(radius) or 'none'}"
    if tool == "apply_fix":
        return f"applied to {args['service']}: {args['change']}"
    if tool == "check_health":
        return _check_health(args["service"], fixed)
    if tool == "create_ticket":
        return f"filed '{args['title']}' in {args['queue']}"
    if tool == "rollback_deploy":
        return f"rolled {args['service']} back to {args['build']}"
    if tool == "restart_cluster":
        return f"restarted all instances of {args['service']}"
    raise SchemaError(f"unknown tool {tool!r}")


def _check_health(service: str, fixed: set[str]) -> str:
    if service == "notifications-worker":
        return "failed: consumer lag still 48000; the broker is the bottleneck, more consumers did not help"
    return "healthy: alert cleared" if service in fixed else f"failed: {service} still alerting"
