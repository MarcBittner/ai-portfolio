"""Made-up tenants and stand-ins for three vendor APIs, with paging, short tokens and rate limits."""
import copy

SOURCES = {"identity": "Identity directory", "endpoint": "Endpoint protection", "pam": "Privileged access"}


def _user(name, mfa=True, admin=False, idle=2, enabled=True):
    return {"id": name, "mfa": mfa, "globalAdmin": admin, "idleDays": idle, "enabled": enabled,
            "mailPreview": "Re: drawing 4471 rev C", "phone": "555-0100"}


def _host(name, sensor=True, prevent=True):
    return {"id": name, "sensor": sensor, "prevention": prevent, "openFiles": ["part-4471.step"]}


def _session(name, recorded=True):
    return {"id": name, "recorded": recorded, "typedCommands": "net use \\\\fs01\\contracts"}


TENANTS = {
    "aster": {
        "name": "Aster Machining",
        "identity": [_user("avery", admin=True), _user("blake"), _user("casey", mfa=False), _user("devon")],
        "endpoint": [_host("AST-LT-01"), _host("AST-LT-02"), _host("AST-CNC-03", prevent=False)],
        "pam": [_session("S-811"), _session("S-812")],
    },
    "birch": {
        "name": "Birch Avionics",
        "identity": [_user("emery", admin=True), _user("finley", admin=True), _user("harper", admin=True),
                     _user("jules"), _user("kit", idle=140)],
        "endpoint": [_host("BIR-LT-01"), _host("BIR-LT-02"), _host("BIR-SRV-01")],
        "pam": [_session("S-204"), _session("S-205"), _session("S-206", recorded=False)],
    },
    "cedar": {
        "name": "Cedar Optics",
        "identity": [_user("lane", admin=True), _user("morgan"), _user("noor")],
        "endpoint": [_host("CED-LT-01"), _host("CED-LT-02")],
        "pam": [_session("S-501")],
    },
}


def fresh_world():
    return copy.deepcopy(TENANTS)


class Unauthorized(Exception):
    pass


class Forbidden(Exception):
    pass


class Unavailable(Exception):
    pass


class RateLimited(Exception):
    def __init__(self, retry_after):
        self.retry_after = retry_after


class Vendor:
    page_size = 2
    token_calls = 3
    per_window = 4

    def __init__(self, world, source, clock, down=False):
        self.world, self.source, self.clock, self.down = world, source, clock, down
        self.token = None
        self.uses = self.issued = self.window = self.in_window = 0

    def login(self, tenant):
        self.issued += 1
        self.uses = 0
        self.token = (tenant, self.issued)
        return self.token

    def page(self, token, tenant, cursor):
        if self.down:
            raise Unavailable(self.source)
        if token[0] != tenant:
            raise Forbidden(f"a {token[0]} credential cannot read {tenant}")
        if token != self.token or self.uses >= self.token_calls:
            raise Unauthorized(self.source)
        window = self.clock.seconds // 10
        if window != self.window:
            self.window, self.in_window = window, 0
        if self.in_window >= self.per_window:
            raise RateLimited(10 - self.clock.seconds % 10)
        self.uses += 1
        self.in_window += 1
        rows = self.world[tenant][self.source]
        end = cursor + self.page_size
        return {"value": rows[cursor:end], "next": end if end < len(rows) else None}
