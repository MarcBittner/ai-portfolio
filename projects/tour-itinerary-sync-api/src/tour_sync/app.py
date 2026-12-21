from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import service
from .db import LOCK, connect, reset, seed

STATIC = Path(__file__).parent / "static"


def create_app() -> FastAPI:
    con = connect()
    seed(con)
    replicas: dict[str, dict] = {}
    cursors: dict[str, int] = {}
    api = FastAPI(title="Tour itinerary sync API")

    class PersonIn(BaseModel):
        name: str
        role: str

    class Patch(BaseModel):
        rev: int
        fields: dict[str, str]

    @api.get("/health")
    def health():
        return {"ok": True}

    @api.post("/api/reset")
    def reset_demo():
        with LOCK:
            reset(con)
            replicas.clear()
            cursors.clear()
        return {"reset": True}

    @api.get("/api/tours/{tour_id}")
    def tour(tour_id: int):
        try:
            return service.snapshot(con, tour_id)
        except service.NotFound:
            raise HTTPException(404, "no such tour") from None

    @api.post("/api/tours/{tour_id}/personnel", status_code=201)
    def add_person(tour_id: int, body: PersonIn):
        try:
            return service.add_person(con, tour_id, body.name, body.role)
        except service.NotFound:
            raise HTTPException(404, "no such tour") from None

    @api.patch("/api/{entity}/{entity_id}")
    def patch(entity: str, entity_id: int, body: Patch):
        if entity not in service.EDITABLE:
            raise HTTPException(404, "unknown entity")
        try:
            return service.update(con, entity, entity_id, body.rev, body.fields)
        except service.NotFound:
            raise HTTPException(404, "not found") from None
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        except service.Conflict as e:
            return JSONResponse({"error": "stale-revision", "current": e.current}, status_code=409)

    @api.get("/api/changes")
    def changes(since: int = 0):
        return service.changes_since(con, since)

    @api.post("/api/clients/{client}/sync")
    def client_sync(client: str, x_full: str | None = Header(default=None)):
        with LOCK:
            since = 0 if x_full else cursors.get(client, 0)
            replica = {} if x_full else replicas.setdefault(client, {})
            pulled = 0
            while True:
                page = service.changes_since(con, since)
                service.apply_client(replica, page)
                pulled += len(page["changes"])
                since = page["cursor"]
                if not page["more"]:
                    break
            replicas[client], cursors[client] = replica, since
            return {"client": client, "pulled": pulled, "cursor": since,
                    "legs": sorted(replica.get("leg", {}).values(), key=lambda x: x["id"])}

    @api.post("/api/integrations/flights/poll")
    def poll():
        return {"results": service.poll_provider(con)}

    @api.get("/api/tours/{tour_id}/reconcile")
    def reconcile(tour_id: int):
        return service.reconcile(con, tour_id)

    @api.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    return api


app = create_app()
