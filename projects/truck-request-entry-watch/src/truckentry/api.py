"""The page and its one call. Nothing about a visitor is kept: the browser sends its rule and decisions each time."""

import os
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import rules
from .agent import Agent
from .clientsystem import serve
from .data import BROKERS, LETTER_BROKERS, build, shown
from .forms import FIELD_NAMES, FIELDS, PAGE
from .read import load_recorded, read_request
from .watch import six_weeks

STATIC = Path(__file__).with_name("static")


class Decision(BaseModel):
    id: str = Field(max_length=12)
    field: Literal["policy", "company", "vin", "year", "make", "value", "start_date"]
    value: str = Field(max_length=40)


class Ask(BaseModel):
    rule: rules.Rule = rules.Rule()
    show: str | None = Field(None, max_length=30)
    decisions: list[Decision] = Field(default=[], max_length=60)
    later: bool = False


class Store:
    """The made-up requests, read once from their PDFs when the app starts."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.world = build(folder)
        recorded = load_recorded()
        self.items = {i["id"]: i for i in self.world["past"] + self.world["stream"]}
        self.readings = {k: read_request(i, folder, recorded) for k, i in self.items.items()}
        self.examples = self._examples()

    def _examples(self) -> list[dict]:
        past = self.world["past"]

        def first(label, test):
            return {"id": next(i["id"] for i in past if test(i)), "label": label}

        return [
            first("Vehicle number mistyped", lambda i: i["slip"] == "vin_typo"),
            first("A slip the check digit misses", lambda i: i["slip"] == "vin_twin"),
            first("No value given", lambda i: i["slip"] == "no_value"),
            first("A free letter", lambda i: i["broker"] in LETTER_BROKERS and not i["slip"]
                  and i["right"]["value"] <= 150_000),
            first("A fixed form", lambda i: i["broker"] not in LETTER_BROKERS and not i["slip"]
                  and i["right"]["value"] <= 150_000),
        ]


def _document(store: Store, item_id: str, marked: list[str]) -> dict:
    item, reading = store.items[item_id], store.readings[item_id]
    return {"id": item_id, "broker": item["broker"], "received": shown("start_date", item["received"]),
            "letter": item["layout"] == "letter", "width": PAGE[0], "height": PAGE[1], "words": reading["words"],
            "marks": [reading["places"][f] for f in marked if f in reading["places"]]}


def _rows(fields: dict, right: dict) -> list[dict]:
    wrong = rules.differs(fields, right)
    return [{"name": FIELD_NAMES[f], "value": shown(f, fields[f]),
             "right": shown(f, right[f]) if f in wrong else None} for f in FIELDS]


def _shown(store: Store, item_id: str, ask: Ask, agent: Agent) -> dict:
    item, reading = store.items[item_id], store.readings[item_id]
    reasons = rules.judge(item, reading, ask.rule, store.world)
    decided = {d.field: rules.typed_value(d.field, d.value) for d in ask.decisions if d.id == item_id}
    yours = bool(reasons) and all(r["field"] in decided for r in reasons)
    out = _document(store, item_id, [r["field"] for r in reasons])
    out |= {"reasons": reasons, "entry": None, "decided": yours, "note": None}
    if reasons and not yours:
        return out
    fields = reading["values"] | (decided if yours else {})
    agent.enter(item["ref"], fields)
    [saved] = agent.read(item["ref"])
    out["entry"] = _rows(saved["fields"], fields if yours else item["right"])
    if not yours and rules.hidden_from_sum(fields["vin"], item["right"]["vin"]):
        out["note"] = f"The check digit of this wrong number still comes out: {rules.SAME_IN_SUM}"
    return out


def _bound(figures: dict) -> dict:
    wrong, seen, limit = figures["wrong"], figures["alone"], rules.CLIENT_LIMIT
    return {"wrong": wrong, "seen": seen, "at_most": round(100 * rules.upper_bound(wrong, seen), 1),
            "if_none": round(100 * rules.upper_bound(0, seen), 1), "limit": round(100 * limit),
            "more": rules.more_needed(wrong, seen, limit), "clean_needed": rules.more_needed(0, 0, limit)}


def _later(store: Store, rule: rules.Rule, agent: Agent) -> dict:
    report = six_weeks(store.world, store.readings, rule, agent)
    for row in report["to_correct"]:
        row["entered"] = shown("start_date", row["entered"])
        row["received"] = shown("start_date", row["received"])
    changed = [i for i in store.world["stream"] if i["layout"] == "C_new"]
    first = changed[0]["id"]
    report["changed_page"] = _document(store, first, ["start_date"])
    report["changed_page"]["likeness"] = round(100 * store.readings[first]["likeness"])
    noticed = report["noticed"]
    if noticed:
        noticed["received"] = shown("start_date", noticed["received"])
    else:
        report["wrong_entries"] = len(changed)
    return report


def create_app(folder: Path | None = None) -> FastAPI:
    state: dict = {}

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        home = folder or Path(os.environ.get("DATA_DIR") or Path(tempfile.gettempdir()) / "truckentry")
        state["store"] = Store(home)
        state["client"] = serve(home / "client-system.db")
        yield
        state["client"].stop()

    app = FastAPI(title="Which truck requests may the agent enter alone?", lifespan=lifespan)

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.post("/api/run")
    def run(ask: Ask):
        store: Store = state["store"]
        show = ask.show or store.examples[0]["id"]
        if show not in store.items:
            raise HTTPException(404, "There is no such request.")
        agent = Agent(state["client"].url, uuid.uuid4().hex)
        try:
            figures = rules.figures(store.world, store.readings, ask.rule, [d.model_dump() for d in ask.decisions])
            current = _shown(store, show, ask, agent)
            later = None
            if ask.later:
                # A run of its own: the request shown above must not count as already entered.
                watch = Agent(state["client"].url, uuid.uuid4().hex)
                try:
                    later = _later(store, ask.rule, watch)
                finally:
                    watch.drop()
                    watch.close()
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        except httpx.HTTPError as error:
            raise HTTPException(424, "The client's system did not answer. Press the control again.") from error
        finally:
            agent.drop()
            agent.close()
        wrong = set(figures.pop("wrong_ids"))
        listed = [{"id": i["id"], "label": f"{i['id']}, Broker {i['broker']}: " + (
            "to a person" if rules.judge(i, store.readings[i["id"]], ask.rule, store.world)
            else "entered, wrong" if i["id"] in wrong else "entered")} for i in store.world["past"]]
        letters = [i for i in store.world["past"] if i["layout"] == "letter"]
        misread = sum(bool(rules.differs(store.readings[i["id"]]["values"], i["says"])) for i in letters)
        return {"figures": figures, "bound": _bound(figures), "shown": current, "examples": store.examples,
                "requests": listed, "later": later,
                "letters": {"past": len(letters), "misread": misread}, "brokers": list(BROKERS)}

    @app.get("/api/documents/{item_id}.pdf")
    def document(item_id: str):
        store: Store = state["store"]
        if item_id not in store.items:
            raise HTTPException(404, "There is no such request.")
        return FileResponse(store.folder / f"{item_id}.pdf", media_type="application/pdf")

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
