"""The signs: one data contract in the Open Data Contract Standard. The figure is read from it."""

import copy
import datetime as dt
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import jsonschema
import yaml

FINISHED = {"passed_test": ("passed_on", "passed the test"),
            "opened_last_page": ("last_page_on", "opened the last page of the course")}
WITHIN = {"calendar_year": "in the calendar year", "days_365": "in the last 365 days"}
CURATED = "completion_by_person"


@dataclass(frozen=True)
class Signs:
    finished: str = "passed_test"
    window: str = "calendar_year"
    sign: bool = True


@dataclass(frozen=True)
class Definition:
    column: str
    window: str
    sentence: str

    def first_day(self, through: dt.date) -> dt.date:
        return dt.date(through.year, 1, 1) if self.window == "calendar_year" else through - dt.timedelta(days=364)


def _folder() -> Path:
    # In the image the contract sits beside the package; in a checkout it is two levels up.
    here = Path(__file__).resolve()
    return next(p / "contract" for p in here.parents if (p / "contract").is_dir())


@cache
def _base() -> dict:
    return yaml.safe_load((_folder() / "completions.odcs.yaml").read_text())


@cache
def _validator() -> jsonschema.Draft201909Validator:
    return jsonschema.Draft201909Validator(json.loads((_folder() / "odcs-json-schema-v3.1.0.json").read_text()))


def validate(contract: dict) -> None:
    _validator().validate(contract)


def table(contract: dict, name: str) -> dict | None:
    return next((t for t in contract["schema"] if t["name"] == name), None)


def setting(contract: dict, name: str):
    props = table(contract, CURATED).get("customProperties", [])
    return next((p["value"] for p in props if p["property"] == name), None)


def for_signs(signs: Signs) -> dict:
    """This visitor's copy of the contract, checked against the standard again."""
    contract = copy.deepcopy(_base())
    curated = table(contract, CURATED)
    chosen = {"finishedMeans": signs.finished, "finishedWithin": signs.window}
    for prop in curated["customProperties"]:
        prop["value"] = chosen.get(prop["property"], prop["value"])
    if not signs.sign:
        curated["customProperties"] = [p for p in curated["customProperties"] if p["property"] != "finishedMeans"]
    validate(contract)
    return contract


def definition(contract: dict) -> Definition | None:
    means, within = setting(contract, "finishedMeans"), setting(contract, "finishedWithin")
    if means not in FINISHED or within not in WITHIN:
        return None
    column, words = FINISHED[means]
    return Definition(column, within, f"Finished means the nurse {words} {WITHIN[within]}, by the clinic's own date.")


def excerpt(contract: dict) -> str:
    curated = table(contract, CURATED)
    return yaml.safe_dump({"name": curated["name"], "customProperties": curated["customProperties"]},
                          sort_keys=False, width=90)
