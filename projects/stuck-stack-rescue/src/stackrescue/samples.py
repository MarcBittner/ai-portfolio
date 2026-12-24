from pathlib import Path

ROOT = Path(__file__).parent / "samples"
TITLES = {
    "parcel-map": "Database upgrade, nested stacks",
    "geo-workers": "Launch template deleted by hand",
    "alert-fanout": "Permission and daily limit",
}


def load(name: str) -> dict:
    if name not in TITLES:
        raise KeyError(name)
    templates: dict = {}
    for path in sorted((ROOT / name).glob("*.yaml")):
        stack, version, _ = path.name.rsplit(".", 2)
        templates.setdefault(stack, {})[version] = path.read_text()
    return {"id": name, "title": TITLES[name], "events": (ROOT / name / "events.json").read_text(),
            "templates": templates}
