"""Reads pasted name=value settings: which point at production, which carry a credential."""
import re

SECRET = re.compile(r"(?i)\b(password|pwd|secret|token|api[_-]?key|accountkey|sharedaccesskey)(\"?\s{0,4}[=:]\s{0,4})"
                    r"(\"[^\"\n]{0,500}\"|'[^'\n]{0,500}'|[^;\s,\"'<>]{1,500})")
URL_SECRET = re.compile(r"(?<=://)([^/\s:@]{1,100}):([^/\s@]{1,200})@")
PROD = re.compile(r"(?i)(?<![a-z])(prod|prd|production|live)(?![a-z])")


def scan(text):
    lines, removed, prod = [], 0, 0
    for number, raw in enumerate(text.splitlines(), 1):
        clean, a = SECRET.subn(lambda m: m[1] + m[2] + "[removed]", raw)
        clean, b = URL_SECRET.subn(r"\1:[removed]@", clean)
        removed += a + b
        if not clean.strip():
            continue
        points = bool(PROD.search(clean))
        prod += points
        if points or a or b:
            lines.append({"line": number, "text": clean.strip()[:300], "production": points, "secret": bool(a or b)})
    return {"found": lines[:100], "production": prod, "removed": removed, "clean": text if not removed else
            URL_SECRET.sub(r"\1:[removed]@", SECRET.sub(lambda m: m[1] + m[2] + "[removed]", text))}
