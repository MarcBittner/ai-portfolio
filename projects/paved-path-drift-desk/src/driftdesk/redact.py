import re

KNOWN = r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|sk_(?:live|test)_[A-Za-z0-9]{12,}|xox[baprs]-[A-Za-z0-9-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
KEYED = re.compile(r"""(?ix)((?:password|passwd|secret|token|api_?key|private_key)[A-Za-z0-9_]*["']?\s*(?:[:=]|,?\s*\n\s*value\s*:)\s*)(["']?)([^\s"'${}<][^\s"']{7,})(\2)""")
NOT_A_VALUE = re.compile(r"^(var\.|local\.|module\.|data\.|aws_|google_|arn:|projects/|secretKeyRef|valueFrom|true$|false$)")


def secrets_in(text: str) -> list[str]:
    found = re.findall(KNOWN, text)
    found += [m.group(3) for m in KEYED.finditer(text) if not NOT_A_VALUE.match(m.group(3))]
    return list(dict.fromkeys(found))


def redact(text: str) -> tuple[str, int]:
    values = secrets_in(text)
    for n, v in enumerate(sorted(values, key=len, reverse=True), 1):
        text = text.replace(v, f"<SECRET_{n}>")
    return text, len(values)
