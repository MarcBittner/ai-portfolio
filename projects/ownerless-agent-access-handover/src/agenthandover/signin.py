"""The sign-in (authorization) server, built on Authlib: client credentials (RFC 6749), signed
access tokens (RFC 9068), introspection (RFC 7662) and revocation (RFC 7009)."""

import base64
import json
import secrets
import time

from authlib.oauth2.rfc6749 import (
    AuthorizationServer,
    ClientMixin,
    OAuth2Payload,
    OAuth2Request,
    grants,
)
from authlib.oauth2.rfc6749.errors import UnauthorizedClientError
from authlib.oauth2.rfc7009 import RevocationEndpoint
from authlib.oauth2.rfc7662 import IntrospectionEndpoint
from authlib.oauth2.rfc9068 import JWTBearerTokenGenerator
from joserfc.jwk import ECKey, KeySet
from starlette.responses import JSONResponse

from .data import SERVICES
from .registry import TokenRecord, Worlds

ISSUER = "https://sign-in.demo.invalid"
TOKEN_SECONDS = 3600
ALGORITHM = "ES256"


def audience(service: str) -> str:
    return f"https://{service}.demo.invalid"


class Client(ClientMixin):
    """An agent, or one of the three services, as the sign-in server knows it."""

    def __init__(self, client_id: str, secret: str, grant_types: tuple[str, ...], scopes):
        self.client_id = client_id
        self.secret = secret
        self.grant_types = grant_types
        self.scopes = scopes

    def get_client_id(self):
        return self.client_id

    def get_default_redirect_uri(self):
        return None

    def get_default_scope(self):
        return " ".join(self.scopes)

    def get_allowed_scope(self, scope):
        return " ".join(s for s in (scope or "").split() if s in self.scopes)

    def check_redirect_uri(self, redirect_uri):
        return False

    def check_client_secret(self, client_secret):
        return secrets.compare_digest(self.secret, client_secret)

    def check_endpoint_auth_method(self, method, endpoint):
        return method == "client_secret_basic"

    def check_response_type(self, response_type):
        return False

    def check_grant_type(self, grant_type):
        return grant_type in self.grant_types


class _Payload(OAuth2Payload):
    def __init__(self, form: dict[str, str]) -> None:
        self.form = form

    @property
    def data(self):
        return self.form

    @property
    def datalist(self):
        return {k: [v] for k, v in self.form.items()}


class FormRequest(OAuth2Request):
    def __init__(self, method: str, uri: str, headers, form: dict[str, str]) -> None:
        super().__init__(method, uri, headers=headers)
        self._form = form
        self.payload = _Payload(form)

    @property
    def args(self):
        return {}

    @property
    def form(self):
        return self._form


class SignInServer(AuthorizationServer):
    def __init__(self, worlds: Worlds) -> None:
        super().__init__()
        self.worlds = worlds
        key = ECKey.generate_key("P-256", auto_kid=True)
        self.private_keys = KeySet([key])
        self.public_keys = KeySet.import_key_set(self.private_keys.as_dict(private=False))
        self.services = {
            name: Client(f"service-{name}", secrets.token_urlsafe(24), (), ())
            for name in SERVICES
        }
        self.register_token_generator(
            "default",
            _Tokens(issuer=ISSUER, alg=ALGORITHM, expires_generator=TOKEN_SECONDS),
        )
        self.register_grant(AgentCredentials)
        self.register_endpoint(Introspection)
        self.register_endpoint(Revocation)

    def query_client(self, client_id):
        for service in self.services.values():
            if service.client_id == client_id:
                return service
        world = self.worlds.by_client_id(client_id)
        agent = world.agent_by_client_id(client_id) if world else None
        if not agent:
            return None
        return Client(agent.client_id, agent.secret, ("client_credentials",), agent.rights)

    def resolve_jwks(self):
        return self.private_keys

    def save_token(self, token, request):
        world = self.worlds.by_client_id(request.client.client_id)
        world.tokens[token["access_token"]] = TokenRecord(
            client_id=request.client.client_id,
            scope=token.get("scope", ""),
            audiences=[audience(s) for s in SERVICES],
            expires_at=time.time() + token["expires_in"],
        )

    def find_token(self, token_string: str) -> tuple[TokenRecord | None, bool]:
        """The record, and whether the registry still allows the agent that holds it."""
        world = self.worlds.by_client_id(_holder(token_string))
        record = world.tokens.get(token_string) if world else None
        if not record:
            return None, False
        agent = world.agent_by_client_id(record.client_id)
        return record, bool(agent) and not agent.paused

    def create_oauth2_request(self, request):
        return request

    def handle_response(self, status, body, headers):
        return JSONResponse(body, status_code=status, headers=dict(headers))

    def send_signal(self, name, *args, **kwargs):
        pass


def _holder(token_string: str) -> str:
    """The client named in the token, read only to find the visitor's records; whether the token
    is genuine is decided by the lookup of the whole string."""
    try:
        part = token_string.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=="))["client_id"]
    except (IndexError, KeyError, ValueError, TypeError):
        return ""


class _Tokens(JWTBearerTokenGenerator):
    def get_audiences(self, client, user, scope, request=None):
        return [audience(s) for s in SERVICES]


class AgentCredentials(grants.ClientCredentialsGrant):
    TOKEN_ENDPOINT_AUTH_METHODS = ["client_secret_basic"]

    def validate_token_request(self):
        super().validate_token_request()
        world = self.server.worlds.by_client_id(self.request.client.client_id)
        if world.agent_by_client_id(self.request.client.client_id).paused:
            raise UnauthorizedClientError("The agent is paused.")


class Introspection(IntrospectionEndpoint):
    SUPPORTED_ENDPOINT_AUTH_METHODS = ["client_secret_basic"]
    CLIENT_AUTH_METHODS = ["client_secret_basic"]

    def query_token(self, token_string, token_type_hint):
        record, allowed = self.server.find_token(token_string)
        return _Active(record, allowed) if record else None

    def check_permission(self, token, client, request):
        name = client.client_id.removeprefix("service-")
        return audience(name) in token.record.audiences

    def introspect_token(self, token):
        return {"active": True, "client_id": token.record.client_id, "scope": token.record.scope}


class _Active:
    def __init__(self, record: TokenRecord, allowed: bool) -> None:
        self.record = record
        self.allowed = allowed

    def is_expired(self):
        return time.time() >= self.record.expires_at

    def is_revoked(self):
        return self.record.withdrawn or not self.allowed

    def check_client(self, client):
        return self.record.client_id == client.client_id


class Revocation(RevocationEndpoint):
    CLIENT_AUTH_METHODS = ["client_secret_basic"]

    def query_token(self, token_string, token_type_hint):
        record, allowed = self.server.find_token(token_string)
        return _Active(record, allowed) if record else None

    def revoke_token(self, token, request):
        token.record.withdrawn = True
