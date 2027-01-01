"""A small SCIM 2.0 directory (RFC 7644). Only the tool server talks to it; it has no public route."""

import uuid

import httpx
from scim2_models import Context, Error, Group, GroupMember, ListResponse, PatchOp, PatchOperation, User
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from . import data

BASE = "/scim/v2"


def _scim(model, status: int = 200) -> JSONResponse:
    return JSONResponse(model.model_dump(), status_code=status, media_type="application/scim+json")


def user_body(hire: dict) -> dict:
    return User(user_name=data.username(hire), display_name=f"New {hire['title']}", active=True,
                user_type=hire["employment"]).model_dump(scim_ctx=Context.RESOURCE_CREATION_REQUEST)


def add_member_body(user_id: str) -> dict:
    operation = PatchOperation[Group](op="add", path="members", value=[{"value": user_id}])
    return PatchOp[Group](operations=[operation]).model_dump(scim_ctx=Context.RESOURCE_PATCH_REQUEST)


class Directory:
    def __init__(self, hire: dict):
        self.users: dict[str, User] = {}
        self.groups = {name: Group(id=name, display_name=item["label"], members=[])
                       for name, item in data.ITEMS.items()}
        self.laptops: dict[str, str] = {}
        self.app = Starlette(routes=[
            Route(f"{BASE}/Users", self._find, methods=["GET"]),
            Route(f"{BASE}/Users", self._create, methods=["POST"]),
            Route(f"{BASE}/Groups/{{group_id}}", self._patch, methods=["PATCH"]),
        ])
        self.hire = hire
        previous = hire.get("previous_department")
        if previous:
            # A transfer already has an account, the company seats and the old team's access.
            user = self._store(User(user_name=data.username(hire), active=True))
            for name in data.bundle(previous):
                self.groups[name].members.append(GroupMember(value=user.id))

    def _store(self, user: User) -> User:
        user.id = str(uuid.uuid5(uuid.NAMESPACE_URL, user.user_name))
        self.users[user.id] = user
        return user

    def _named(self, name: str) -> User | None:
        return next((u for u in self.users.values() if u.user_name == name), None)

    async def _find(self, request):
        wanted = request.query_params.get("filter", "").removeprefix('userName eq "').removesuffix('"')
        found = [u for u in [self._named(wanted)] if u]
        return _scim(ListResponse[User](total_results=len(found), resources=found))

    async def _create(self, request):
        user = User.model_validate(await request.json())
        if self._named(user.user_name):
            return _scim(Error(status=409, scim_type="uniqueness", detail="userName is taken"), 409)
        return _scim(self._store(user), 201)

    async def _patch(self, request):
        group = self.groups.get(request.path_params["group_id"])
        if group is None:
            return _scim(Error(status=404, detail="no such group"), 404)
        patch = PatchOp[Group].model_validate(await request.json(), scim_ctx=Context.RESOURCE_PATCH_REQUEST)
        patch.patch(group)
        return _scim(group)

    async def send(self, method: str, path: str, **kwargs) -> httpx.Response:
        transport = httpx.ASGITransport(app=self.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://directory") as client:
            return await client.request(method, path, **kwargs)

    async def user_id(self) -> str | None:
        found = await self.send("GET", f"{BASE}/Users",
                                params={"filter": f'userName eq "{data.username(self.hire)}"'})
        resources = found.json().get("Resources") or []
        return resources[0]["id"] if resources else None

    def groups_of_hire(self) -> list[str]:
        user = self._named(data.username(self.hire))
        return sorted(name for name, group in self.groups.items()
                      if user and any(m.value == user.id for m in group.members or []))

    def snapshot(self) -> tuple:
        return (len(self.users), tuple(self.groups_of_hire()), tuple(sorted(self.laptops.items())))
