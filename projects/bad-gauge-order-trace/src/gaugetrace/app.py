import os
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from gaugetrace import search
from gaugetrace.engine import Plant

PACKAGE = Path(__file__).parent
Choice = Literal["last_good", "earliest", "likely"]
OrderNo = Query(max_length=12, pattern=r"^SO-\d+$")
Serial = Query(max_length=12, pattern=r"^\d\d-\d{6}$")


def create_app(data: Path | None = None) -> FastAPI:
    plant = Plant(Path(data or os.environ.get("DATA_DIR", "data")))
    one_at_a_time = threading.Lock()  # keeps memory small; a question takes under a second
    app = FastAPI(title="Bad gauge order trace", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/run")
    def run(choice: Choice = "last_good"):
        with one_at_a_time:
            return plant.run(choice)

    @app.get("/api/order")
    def order(choice: Choice = "last_good", order_no: str = OrderNo):
        with one_at_a_time:
            serials = plant.order(choice, order_no)
        if serials is None:
            raise HTTPException(404, "This order is not on the list for this choice.")
        return {"order_no": order_no, "serials": serials}

    @app.get("/api/way")
    def way(choice: Choice = "last_good", serial: str = Serial, life: int = Query(1, ge=1, le=9)):
        with one_at_a_time:
            found = plant.way(choice, serial, life)
        if found is None:
            raise HTTPException(404, "This instrument was not measured with the doubted gauge.")
        return found

    @app.get("/api/practice")
    def practice():
        p = plant.facts["practice"]
        return {"table": p["table"], "shown": p["shown"], "set_on": p["set_on"], "draws": search.DRAWS}

    @app.get("/api/code")
    def code():
        return {"sql": (PACKAGE / "question.sql").read_text(),
                "spark": (PACKAGE / "spark_job.py").read_text()}

    @app.get("/")
    def page():
        return FileResponse(PACKAGE / "web" / "index.html")

    app.mount("/web", StaticFiles(directory=PACKAGE / "web"), name="web")
    return app
