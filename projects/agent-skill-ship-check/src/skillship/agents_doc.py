"""The text agents read, made from the same OpenAPI description as the API page."""

from pathlib import Path

PATH = Path(__file__).parent / "static" / "agents.txt"


def _fields(schema, spec):
    while "$ref" in schema:
        schema = spec["components"]["schemas"][schema["$ref"].rsplit("/", 1)[1]]
    required = set(schema.get("required", []))
    return [f"  - {name}{'' if name in required else ' (optional)'}: {field.get('description', '')}".rstrip(": ")
            for name, field in schema.get("properties", {}).items()]


def render(spec):
    lines = [f"# {spec['info']['title']}", "", spec["info"]["description"], ""]
    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            lines += [f"## {method.upper()} {path}", operation.get("description") or operation["summary"]]
            for kind, body in operation.get("requestBody", {}).get("content", {}).items():
                lines += [f"Body ({kind}):", *_fields(body["schema"], spec)]
            for parameter in operation.get("parameters", []):
                lines.append(f"Query or path value: {parameter['name']}")
            answers = [f"{code} {answer['description']}" for code, answer in operation["responses"].items()]
            lines += ["Answers: " + "; ".join(answers), ""]
    return "\n".join(lines)


if __name__ == "__main__":
    from .api import app

    PATH.write_text(render(app.openapi()))
