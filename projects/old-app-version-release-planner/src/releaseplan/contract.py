"""Does a changed response still satisfy what one app version reads from it?"""
from typing import Any

MISSING = object()


def kind_of(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    return {str: "string", list: "array", dict: "object"}[type(v)]


def values_at(doc: Any, path: str) -> list[Any]:
    """Every value the path reaches. MISSING where a step does not exist; an empty list yields nothing."""
    found = [doc]
    for step in path.split("."):
        each = step.endswith("[]")
        key = step.removesuffix("[]")
        nxt: list[Any] = []
        for v in found:
            if key:
                v = v.get(key, MISSING) if isinstance(v, dict) else MISSING
            if each and isinstance(v, list):
                nxt += v
            else:
                nxt.append(MISSING if each else v)
        found = nxt
    return found


def why_not(value: Any, want: Any) -> str:
    if isinstance(want, dict):
        if value in want["one_of"] or want.get("unknown", "crash") == "skip":
            return ""
        shown = "nothing" if value is MISSING else "null" if value is None else f'"{value}"'
        return f"gets {shown}, but this version only knows {', '.join(map(str, want['one_of']))}"
    optional = want.endswith("?")
    want = want.rstrip("?")
    a_want = f"{'an' if want[0] in 'ao' else 'a'} {want}"
    if value is MISSING:
        return "" if optional else f"expects {a_want}, and the field is gone"
    if value is None:
        return "" if optional or want == "any" else f"expects {a_want}, and gets null"
    got = kind_of(value)
    return "" if want in ("any", got) else f"expects {a_want}, and gets {'an' if got[0] in 'ao' else 'a'} {got}"


def breaks(reads: dict[str, dict[str, Any]], endpoint: str, before: Any, after: Any) -> dict[str, list]:
    problems, unproven, already = [], [], []
    for path, want in reads.get(endpoint, {}).items():
        now = values_at(after, path)
        if not now:
            unproven.append(path)
            continue
        why = next((w for v in now if (w := why_not(v, want))), "")
        if not why:
            continue
        if any(why_not(v, want) for v in values_at(before, path)):
            already.append(path)
        else:
            problems.append({"path": path, "why": why})
    return {"problems": problems, "unproven": unproven, "already": already}
