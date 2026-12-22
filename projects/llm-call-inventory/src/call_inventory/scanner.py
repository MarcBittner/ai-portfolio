"""Static scan of Python source for LLM calls. Code is parsed, never imported or run."""

import ast
import re
from dataclasses import asdict, dataclass

CALLS = {
    "messages.create": "anthropic",
    "messages.stream": "anthropic",
    "messages.batches.create": "anthropic",
    "chat.completions.create": "openai",
    "responses.create": "openai",
    "batches.create": "openai",
    "invoke_model": "bedrock",
    "invoke_model_with_response_stream": "bedrock",
    "converse": "bedrock",
    "converse_stream": "bedrock",
}

HOSTS = {"together": "together", "openrouter": "openrouter", "groq": "groq", "azure": "azure-openai"}

DATA_WORDS = {
    "PHI": ("participant", "patient", "clinician", "transcript", "visit", "diagnosis", "mrn"),
    "customer confidential": ("policy", "rubric", "protocol", "taxonomy", "dialogue", "customer"),
}


@dataclass
class CallSite:
    file: str
    line: int
    function: str
    provider: str
    model: str
    model_source: str
    features: list[str]
    data_class: str
    data_evidence: list[str]
    direct_key: bool
    snippet: str

    def as_dict(self):
        return asdict(self)


def _dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.func.value if isinstance(node.value, ast.Call) else node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _literal(node, constants):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value, "written in the call"
    if isinstance(node, ast.Name) and node.id in constants:
        return constants[node.id], f"constant {node.id}"
    if isinstance(node, ast.Call) and _dotted(node.func) in ("os.getenv", "os.environ.get") and len(node.args) == 2:
        default = _literal(node.args[1], constants)[0]
        return default, f"env {ast.unparse(node.args[0])}, this is the default"
    return "unknown", "decided at run time" if node is not None else "not set in the call"


def _provider_from_clients(tree):
    """The client's base_url and key, which decide the real provider and whether the service holds a key."""
    host, direct = None, False
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _dotted(node.func).split(".")[-1]
        if name in ("OpenAI", "AsyncOpenAI", "Anthropic", "AsyncAnthropic", "AzureOpenAI"):
            direct = True
            for kw in node.keywords:
                if kw.arg in ("base_url", "azure_endpoint"):
                    url = ast.unparse(kw.value).lower()
                    host = next((v for k, v in HOSTS.items() if k in url), "other endpoint")
            if name == "AzureOpenAI":
                host = "azure-openai"
        if name == "client" and node.args and "bedrock" in ast.unparse(node.args[0]):
            direct = True
    return host, direct


def _data_class(function, call):
    names = set()
    if function is not None:
        names.update(a.arg for a in function.args.args + function.args.kwonlyargs)
    for kw in call.keywords:
        names.update(n.id for n in ast.walk(kw.value) if isinstance(n, ast.Name))
    for label, words in DATA_WORDS.items():
        hits = sorted(n for n in names if any(w in re.split(r"[_\W]+", n.lower()) for w in words))
        if hits:
            return label, hits
    return "unclassified", []


def _features(dotted, call):
    given = {kw.arg for kw in call.keywords}
    found = []
    if given & {"tools", "toolConfig"}:
        found.append("tool use")
    if given & {"response_format", "text_format"}:
        found.append("structured output")
    if any("cache_control" in ast.unparse(kw.value) for kw in call.keywords):
        found.append("prompt caching")
    if "batches" in dotted:
        found.append("batch")
    if "stream" in dotted or "stream" in given:
        found.append("streaming")
    return found


def scan_source(source: str, filename: str) -> list[CallSite]:
    tree = ast.parse(source, filename)
    constants = {
        t.id: n.value.value
        for n in tree.body
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
        for t in n.targets
        if isinstance(t, ast.Name)
    }
    host, direct = _provider_from_clients(tree)
    owner = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(fn):
                owner[id(node)] = fn
    sites = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        dotted = _dotted(node.func)
        key = next((k for k in sorted(CALLS, key=len, reverse=True) if dotted == k or dotted.endswith("." + k)), None)
        if key is None:
            continue
        provider = CALLS[key]
        if provider != "bedrock" and host:
            provider = host
        kwargs = {kw.arg: kw.value for kw in node.keywords}
        model, model_source = _literal(kwargs.get("model", kwargs.get("modelId")), constants)
        fn = owner.get(id(node))
        data_class, evidence = _data_class(fn, node)
        sites.append(
            CallSite(
                file=filename,
                line=node.lineno,
                function=fn.name if fn else "(module)",
                provider=provider,
                model=model,
                model_source=model_source,
                features=_features(dotted, node),
                data_class=data_class,
                data_evidence=evidence,
                direct_key=direct,
                snippet=ast.get_source_segment(source, node) or "",
            )
        )
    return sorted(sites, key=lambda s: (s.file, s.line))
