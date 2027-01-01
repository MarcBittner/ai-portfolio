"""Six small SCIM 2.0 services (RFC 7644), one per made-up tool, each on its own loopback port.

Every visitor is a tenant with its own URL prefix, so visitors never share accounts.
"""

import asyncio
import re
import socket
import threading

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

from . import data

URN = "urn:ietf:params:scim:"
USER = URN + "schemas:core:2.0:User"
GROUP = URN + "schemas:core:2.0:Group"
LIST = URN + "api:messages:2.0:ListResponse"
PATCH = URN + "api:messages:2.0:PatchOp"
ERROR = URN + "api:messages:2.0:Error"


class ScimResponse(JSONResponse):
    media_type = "application/scim+json"


def error(status, detail, scim_type=None):
    body = {"schemas": [ERROR], "status": str(status), "detail": detail}
    if scim_type:
        body["scimType"] = scim_type
    return ScimResponse(body, status_code=status)


class Tenant:
    """One visitor's copy of all six tools."""

    def __init__(self):
        self.lock = threading.Lock()
        self.users = {tool: {} for tool in data.TOOLS}
        self.groups = {
            tool: {f"g-{r.replace(':', '-')}": {"displayName": name, "members": []}
                   for r, name in data.RIGHTS.items() if data.tool_of(r) == tool}
            for tool in data.TOOLS
        }
        self.writes = []
        self.attempts = 0
        self.fail_at = None
        for person_id in data.PEOPLE:
            for right in sorted(data.starting_rights(person_id)):
                tool = data.tool_of(right)
                uid = f"u-{person_id}"
                self.users[tool][uid] = {"userName": data.username(person_id), "active": True,
                                         "displayName": data.PEOPLE[person_id]["name"]}
                self.groups[tool][f"g-{right.replace(':', '-')}"]["members"].append(uid)


def user_body(uid, user):
    return {"schemas": [USER], "id": uid, **user}


def group_body(gid, group):
    return {"schemas": [GROUP], "id": gid, "displayName": group["displayName"],
            "members": [{"value": m} for m in group["members"]]}


def listing(resources):
    return ScimResponse({"schemas": [LIST], "totalResults": len(resources), "Resources": resources})


def tool_app(tool, tenants):
    app = FastAPI(openapi_url=None)
    base = "/Tenants/{tenant}/scim/v2"

    def write(tenant, request, action, apply):
        """Count the write, fail it when this is the practice failure, otherwise apply it."""
        with tenant.lock:
            tenant.attempts += 1
            if tenant.attempts == tenant.fail_at:
                tenant.fail_at = None
                response = error(503, "The service is not available. Nothing was changed.")
            else:
                response = apply()
            tenant.writes.append({"tool": tool, "method": request.method, "action": action,
                                  "status": response.status_code})
        return response

    @app.middleware("http")
    async def known_tenant(request: Request, call_next):
        parts = request.url.path.split("/")
        if len(parts) < 3 or tenants.get(parts[2]) is None:
            return error(404, "Unknown tenant.")
        return await call_next(request)

    @app.get(base + "/Users")
    def users(tenant: str, filter: str | None = None):
        rows = tenants.get(tenant).users[tool]
        if filter is not None:
            match = re.fullmatch(r'userName eq "([^"]*)"', filter)
            if not match:
                return error(400, 'Only userName eq "..." is supported.', "invalidFilter")
            rows = {uid: u for uid, u in rows.items() if u["userName"] == match[1]}
        return listing([user_body(uid, u) for uid, u in list(rows.items())])

    @app.post(base + "/Users")
    def create_user(tenant: str, body: dict, request: Request):
        state = tenants.get(tenant)
        name = body.get("userName")

        def apply():
            if not isinstance(name, str) or not name:
                return error(400, "userName is required.", "invalidValue")
            if any(u["userName"] == name for u in state.users[tool].values()):
                return error(409, "userName is already taken.", "uniqueness")
            uid = "u-" + name.split("@")[0]
            state.users[tool][uid] = {"userName": name, "active": True,
                                      "displayName": str(body.get("displayName", name))}
            return ScimResponse(user_body(uid, state.users[tool][uid]), status_code=201)

        return write(state, request, f"create account {name}", apply)

    @app.patch(base + "/Users/{uid}")
    def patch_user(tenant: str, uid: str, body: dict, request: Request):
        state = tenants.get(tenant)
        operations = body.get("Operations")

        def apply():
            if uid not in state.users[tool]:
                return error(404, "No such user.")
            ok = body.get("schemas") == [PATCH] and isinstance(operations, list) and operations
            if not ok or any(o.get("op") != "replace" or o.get("path") != "active"
                             or not isinstance(o.get("value"), bool) for o in operations):
                return error(400, "Only replace of active is supported.", "invalidSyntax")
            state.users[tool][uid]["active"] = operations[-1]["value"]
            return Response(status_code=204)

        value = operations[-1].get("value") if isinstance(operations, list) and operations else None
        return write(state, request, f"set active {value} for {uid}", apply)

    @app.get(base + "/Groups")
    def groups(tenant: str):
        return listing([group_body(gid, g) for gid, g in list(tenants.get(tenant).groups[tool].items())])

    @app.patch(base + "/Groups/{gid}")
    def patch_group(tenant: str, gid: str, body: dict, request: Request):
        state = tenants.get(tenant)
        operations = body.get("Operations")

        def apply():
            group = state.groups[tool].get(gid)
            if group is None:
                return error(404, "No such group.")
            if body.get("schemas") != [PATCH] or not isinstance(operations, list) or not operations:
                return error(400, "Not a PatchOp message.", "invalidSyntax")
            # A PATCH is atomic (RFC 7644 3.5.2): work on a copy and swap it in at the end.
            members = list(group["members"])
            for operation in operations:
                path = str(operation.get("path", ""))
                removal = re.fullmatch(r'members\[value eq "([^"]*)"\]', path)
                if operation.get("op") == "add" and path == "members":
                    for item in operation.get("value") or []:
                        uid = item.get("value") if isinstance(item, dict) else None
                        if uid not in state.users[tool]:
                            return error(400, "No such user.", "invalidValue")
                        if uid not in members:
                            members.append(uid)
                elif operation.get("op") == "remove" and removal:
                    members = [m for m in members if m != removal[1]]
                else:
                    return error(400, "Unsupported operation.", "invalidPath")
            group["members"] = members
            return Response(status_code=204)

        return write(state, request, f"{gid} {operations}", apply)

    return app


class Tools:
    """Runs the six services in one background thread."""

    def __init__(self, tenants):
        self.tenants = tenants
        self.ports = {}
        self.servers = []
        self.thread = None

    def start(self):
        sockets = {}
        for tool in data.TOOLS:
            # The protocol must be named, or asyncio leaves Nagle on and every answer waits about 40 ms.
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP)
            sock.bind(("127.0.0.1", 0))
            sock.listen(64)
            sockets[tool] = sock
            self.ports[tool] = sock.getsockname()[1]
        self.servers = [
            uvicorn.Server(uvicorn.Config(tool_app(tool, self.tenants), log_level="warning", lifespan="off"))
            for tool in data.TOOLS
        ]

        async def serve():
            await asyncio.gather(*(s.serve(sockets=[sockets[t]]) for s, t in zip(self.servers, data.TOOLS)))

        self.thread = threading.Thread(target=asyncio.run, args=(serve(),), daemon=True)
        self.thread.start()

    def stop(self):
        for server in self.servers:
            server.should_exit = True
        self.thread.join(timeout=5)

    def base_url(self, tool, tenant):
        return f"http://127.0.0.1:{self.ports[tool]}/Tenants/{tenant}/scim/v2"
