"""The sign-in endpoints and three small services, listening inside the container only. Every
service checks the signature itself (Authlib, RFC 9068), then asks the sign-in server whether the
token is still good (RFC 7662), then checks the right (RFC 6750)."""

from urllib.parse import parse_qsl

import httpx
from authlib.oauth2.rfc6749 import JsonRequest, ResourceProtector
from authlib.oauth2.rfc6749.errors import OAuth2Error
from authlib.oauth2.rfc6750.errors import InvalidTokenError
from authlib.oauth2.rfc9068 import JWTBearerTokenValidator
from fastapi import FastAPI, Request
from starlette.responses import JSONResponse

from .data import CALLS
from .signin import ISSUER, FormRequest, SignInServer, audience


class Validator(JWTBearerTokenValidator):
    def __init__(self, service: str, signin: SignInServer, base_url) -> None:
        super().__init__(issuer=ISSUER, resource_server=audience(service))
        self.signin = signin
        self.client = signin.services[service]
        self.base_url = base_url

    def get_jwks(self):
        return self.signin.public_keys

    def authenticate_token(self, token_string):
        claims = super().authenticate_token(token_string)
        answer = httpx.post(
            f"{self.base_url()}/oauth/introspect",
            data={"token": token_string},
            auth=(self.client.client_id, self.client.secret),
            timeout=5,
        )
        answer.raise_for_status()
        if not answer.json()["active"]:
            raise InvalidTokenError(description="The token is not active.")
        return claims


def build(signin: SignInServer, base_url) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    async def oauth_request(request: Request) -> FormRequest:
        form = dict(parse_qsl((await request.body()).decode()))
        return FormRequest(request.method, str(request.url), request.headers, form)

    # async on purpose: a service thread waits for these answers, so they must not need a thread.
    @app.post("/oauth/token")
    async def token(request: Request):
        return signin.create_token_response(await oauth_request(request))

    @app.post("/oauth/introspect")
    async def introspect(request: Request):
        return signin.create_endpoint_response("introspection", await oauth_request(request))

    @app.post("/oauth/revoke")
    async def revoke(request: Request):
        return signin.create_endpoint_response("revocation", await oauth_request(request))

    for _title, service, right, method, path in CALLS:
        app.add_api_route(
            f"/svc/{service}{path}",
            _endpoint(signin, _protector(service, signin, base_url), service, right, path),
            methods=[method],
        )
    return app


def _protector(service, signin, base_url) -> ResourceProtector:
    protector = ResourceProtector()
    protector.register_token_validator(Validator(service, signin, base_url))
    return protector


def _endpoint(signin, protector, service, right, path):
    def handle(request: Request):
        try:
            claims = protector.validate_request(
                [right], JsonRequest(request.method, str(request.url), request.headers)
            )
        except OAuth2Error as error:
            return JSONResponse({"error": error.error}, status_code=error.status_code)
        world = signin.worlds.by_client_id(claims["client_id"])
        return {"done": _act(world, service, request.method, path)}

    return handle


def _act(world, service: str, method: str, path: str) -> str:
    """The made-up work each service does once the token has passed."""
    if service == "alerts" and method == "GET":
        return f"{3 - len(world.closed_alerts)} open alerts returned."
    if service == "alerts":
        world.closed_alerts.add(1)
        return "Alert 1 is closed."
    if service == "accounts" and method == "GET":
        state = "locked" if 7 in world.locked_accounts else "open"
        return f"The account is {state}."
    if service == "accounts":
        world.locked_accounts.add(7)
        return "The account is now locked."
    world.tickets += 1
    return f"Ticket {world.tickets} opened."
