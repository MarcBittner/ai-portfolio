"""Web app: the MCP endpoint at /mcp, the approval desk and the demo page."""

import contextlib
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.routing import Route

from .gate import ROLES, Gate
from .server import build
from .store import Store

MAX_BODY = 20_000
PAGE = Path(__file__).parent / "static" / "index.html"


class McpEndpoint:
    def __init__(self) -> None:
        self.manager = None

    async def __call__(self, scope, receive, send) -> None:
        length = dict(scope["headers"]).get(b"content-length", b"0")
        if scope["method"] != "POST":
            await JSONResponse({"detail": "Send JSON-RPC with POST."}, status_code=405)(scope, receive, send)
        elif not length.isdigit() or not 0 < int(length) <= MAX_BODY:
            await JSONResponse({"detail": "Request body missing or too large."}, status_code=413)(scope, receive, send)
        else:
            await self.manager.handle_request(scope, receive, send)


def create_app() -> FastAPI:
    gate = Gate(Store())
    endpoint = McpEndpoint()

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        _, endpoint.manager = build(gate)
        async with endpoint.manager.run():
            yield

    app = FastAPI(title="Accounting payments MCP server", lifespan=lifespan)
    app.router.routes.append(Route("/mcp", endpoint=endpoint))

    @app.get("/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(PAGE)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/api/state")
    def state() -> dict:
        with gate.store.lock:
            invoices = gate.store.rows(
                "SELECT i.id, c.name AS customer, i.system, i.amount_cents, i.days_overdue, i.status, i.erp_posting, "
                "c.card_brand, c.card_last4 FROM invoices i JOIN customers c ON c.id = i.customer_id ORDER BY i.id"
            )
            return {
                "invoices": invoices,
                "approvals": list(gate.approvals),
                "audit": list(gate.audit)[::-1],
                "tickets": gate.store.rows("SELECT * FROM tickets ORDER BY id"),
                "roles": ROLES,
            }

    @app.post("/api/approvals/{approval_id}/{decision}")
    def decide(approval_id: str, decision: str) -> dict:
        if decision not in {"approve", "reject"}:
            raise HTTPException(404, "Use approve or reject.")
        item = gate.decide(approval_id, decision == "approve")
        if not item:
            raise HTTPException(404, "No such approval.")
        return item

    @app.post("/api/reset")
    def reset() -> dict:
        gate.reset()
        return {"status": "reset"}

    @app.get("/api/agent-config/{role}")
    def agent_config(role: str, request: Request) -> dict:
        if role not in ROLES:
            raise HTTPException(404, "No such role.")
        host = request.headers.get("host", "localhost")
        scheme = "http" if host.startswith(("localhost", "127.0.0.1")) else "https"
        return {
            "type": "mcp",
            "server_label": "accounting_payments",
            "server_url": f"{scheme}://{host}/mcp",
            "allowed_tools": ROLES[role]["tools"],
            "require_approval": "never",
            "headers": {"Authorization": f"Bearer demo-{role}"},
        }

    return app


app = create_app()
