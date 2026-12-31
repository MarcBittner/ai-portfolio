import re


def normalize(call: str) -> tuple[str, str]:
    """The published list writes paths in lower case with every variable part as {id}."""
    method, path = call.split(" ", 1)
    return method.upper(), re.sub(r"\{[^}]*\}", "{id}", path).lower()
