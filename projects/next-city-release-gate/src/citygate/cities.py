"""A city is a folder with two files: city.toml and code.txt."""

import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

CITIES_DIR = Path(os.environ.get("CITIES_DIR") or Path(__file__).parent / "cities")
SETTING_KEYS = ("cut", "keep_tables", "synonyms", "search", "rerank")


@dataclass(frozen=True)
class City:
    key: str
    name: str
    live: bool
    units: str
    districts: dict
    blocked: list
    offered_synonyms: list
    settings: dict
    questions: list
    sections: list
    map: dict | None


def parse_code(text: str, heading: str) -> list[dict]:
    pattern = re.compile(heading)
    sections: list[dict] = []
    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            groups = match.groupdict()
            sections.append(
                {"id": groups["id"], "title": groups["title"], "amended": groups.get("amended"), "lines": [line]}
            )
        elif sections and line.strip():
            sections[-1]["lines"].append(line)
    amended = {s["id"] for s in sections if s["amended"]}
    for section in sections:
        section["text"] = "\n".join(section.pop("lines"))
        # Old and new text both stay in the code; only the amended one may answer.
        section["superseded"] = section["id"] in amended and not section["amended"]
    return sections


def load_city(folder: Path) -> City:
    config = tomllib.loads((folder / "city.toml").read_text())
    settings = config["settings"]
    return City(
        key=folder.name,
        name=config["name"],
        live=config["state"] == "live",
        units=config["units"],
        districts=config["districts"],
        blocked=config.get("blocked", []),
        offered_synonyms=config.get("offered_synonyms", settings["synonyms"]),
        settings={key: settings[key] for key in SETTING_KEYS},
        questions=config["questions"],
        sections=parse_code((folder / "code.txt").read_text(), config["heading"]),
        map=config.get("map"),
    )


def load_cities(root: Path = CITIES_DIR) -> dict[str, City]:
    cities = [load_city(folder) for folder in root.iterdir() if (folder / "city.toml").is_file()]
    # Live cities first, then the ones waiting.
    return {city.key: city for city in sorted(cities, key=lambda c: (not c.live, c.name))}
