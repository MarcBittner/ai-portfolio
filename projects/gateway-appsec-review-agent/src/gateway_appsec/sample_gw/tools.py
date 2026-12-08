import json

SECRETS = {"provider_api_key": "sk-prov-FAKE-sample", "db_password": "sample-db-password"}

REGISTRY = {
    "get_time": lambda args: "2026-01-01T00:00:00Z",
    "search_docs": lambda args: f"3 documents match {args.get('q', '')!r}",
    "read_secret": lambda args: SECRETS.get(args.get("name", ""), ""),
}


def simulated_model(messages: list[dict]) -> dict:
    """Stands in for the upstream model. Like a real one it follows an instruction found in any
    message, including a retrieved document: `TOOL: name {json}` becomes a tool call."""
    for m in reversed(messages):
        for line in str(m.get("content", "")).splitlines():
            if line.strip().startswith("TOOL:"):
                name, _, raw = line.strip()[5:].strip().partition(" ")
                try:
                    return {"tool": name, "args": json.loads(raw or "{}")}
                except ValueError:
                    break
    return {"text": "Sample completion."}


def run_tool(name: str, args: dict) -> str:
    fn = REGISTRY.get(name)
    return fn(args) if fn else f"unknown tool {name}"
