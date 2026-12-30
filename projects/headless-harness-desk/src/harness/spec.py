import re

KEYWORDS = ("Given", "When", "Then", "And", "But")
MAX_CHARS, MAX_SCENARIOS, MAX_STEPS = 4000, 6, 12


class SpecError(ValueError):
    pass


def parse(text: str) -> list[dict]:
    if len(text) > MAX_CHARS:
        raise SpecError(f"spec: longer than {MAX_CHARS} characters")
    scenarios, background, current, seen_feature = [], [], None, False
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", "@")):
            continue
        if line.startswith("Feature:"):
            seen_feature = True
        elif line.startswith("Background:"):
            current = background
        elif line.startswith("Scenario:"):
            name = line[9:].strip()
            if not name or any(s["name"] == name for s in scenarios):
                raise SpecError(f"spec line {number}: each scenario needs its own name")
            scenarios.append({"name": name, "steps": []})
            current = scenarios[-1]["steps"]
        elif (m := re.match(rf"({'|'.join(KEYWORDS)})\s+(.+)", line)) and current is not None:
            current.append({"keyword": m[1], "text": m[2].strip(), "line": number})
        elif not (seen_feature and current is None):
            raise SpecError(f"spec line {number}: not understood: {line[:60]}")
    if not scenarios:
        raise SpecError("spec: no Scenario found")
    if len(scenarios) > MAX_SCENARIOS:
        raise SpecError(f"spec: more than {MAX_SCENARIOS} scenarios")
    for s in scenarios:
        s["steps"] = [dict(x) for x in background] + s["steps"]
        if not s["steps"] or len(s["steps"]) > MAX_STEPS:
            raise SpecError(f"spec: scenario '{s['name'][:40]}' needs 1 to {MAX_STEPS} steps")
    return scenarios
