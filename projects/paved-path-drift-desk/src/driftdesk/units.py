import re

import yaml

from driftdesk import hcl


def kind_of(text: str) -> str:
    return "terraform" if re.search(r'^\s*(resource|data|variable|provider|module|locals)\b[^\n]*\{', text, re.M) else "yaml"


def parse(text: str) -> list[dict]:
    """Split a file into scannable units, each with the span a fix would replace."""
    if kind_of(text) == "terraform":
        return hcl.parse(text)
    if re.search(r"(^|[\s\[{:,-])[&*][A-Za-z0-9_-]+(\s|$|[,\]}])", text, re.M):
        raise hcl.ParseError("YAML anchors and aliases are not accepted")
    units, start = [], 0
    for m in [*re.finditer(r"^---[ \t]*$", text, re.M), None]:
        end = m.start() if m else len(text)
        chunk = text[start:end]
        try:
            doc = yaml.safe_load(chunk)
        except (yaml.YAMLError, RecursionError) as e:
            raise hcl.ParseError("not valid YAML") from e
        if isinstance(doc, dict):
            if "jobs" in doc:
                uid, typ = f"workflow/{doc.get('name', 'ci')}", "workflow"
            elif "kind" in doc:
                meta = doc.get("metadata") if isinstance(doc.get("metadata"), dict) else {}
                uid, typ = f"{doc['kind']}/{meta.get('name', 'unnamed')}", str(doc["kind"])
            else:
                raise hcl.ParseError("YAML must be a Kubernetes manifest or a CI workflow")
            units.append({"id": uid, "type": typ, "body": doc, "start": start, "end": end})
        elif doc is not None:
            raise hcl.ParseError("YAML must be a Kubernetes manifest or a CI workflow")
        start = m.end() if m else end
    if not units:
        raise hcl.ParseError("nothing to scan: paste Terraform, a Kubernetes manifest or a CI workflow")
    return units
