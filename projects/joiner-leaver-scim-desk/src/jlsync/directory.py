"""Stand-ins for the SCIM 2.0 user API of each app and for the Mac management (MDM) API."""
from . import data

SCIM_USER = "urn:ietf:params:scim:schemas:core:2.0:User"
SCIM_PATCH = "urn:ietf:params:scim:api:messages:2.0:PatchOp"


class Directory:
    def __init__(self):
        self.users = {app: {} for app in data.APPS}
        self.macs = {}
        self.rate_limit = set()
        self.down = set()

    def add(self, app, name, groups, active=True):
        email = data.email(name)
        self.users[app][email] = {"userName": email, "displayName": name, "active": active, "groups": set(groups)}

    def scim(self, app, method, path, body=None):
        """Returns (status, reply) the way a SCIM server would."""
        if app in self.down:
            return 503, {"detail": f"{data.APPS[app]} is not responding"}
        if app in self.rate_limit and method != "GET":
            self.rate_limit.discard(app)
            return 429, {"detail": "rate limited", "Retry-After": 1}
        users = self.users[app]
        if method == "POST" and path == "/Users":
            email = body["userName"]
            if email in users:
                return 409, {"detail": "userName already exists", "scimType": "uniqueness"}
            users[email] = {"userName": email, "displayName": body["displayName"], "active": True, "groups": set()}
            return 201, self.view(app, email)
        email = path.removeprefix("/Users/")
        if email not in users:
            return 404, {"detail": "no such user"}
        if method == "PATCH":
            for op in body["Operations"]:
                if op["path"] == "active":
                    users[email]["active"] = op["value"]
                elif op["op"] == "add":
                    users[email]["groups"] |= {g["value"] for g in op["value"]}
                else:
                    users[email]["groups"] -= {g["value"] for g in op["value"]}
        return 200, self.view(app, email)

    def view(self, app, email):
        u = self.users[app][email]
        return {"schemas": [SCIM_USER], "id": email, "userName": email, "displayName": u["displayName"],
                "active": u["active"], "groups": [{"value": g} for g in sorted(u["groups"])]}

    def mdm(self, command, email, value=None):
        mac = self.macs.get(email)
        if command == "enroll":
            name = value
            self.macs[email] = {"owner": name, "serial": "C02" + str(abs(sum(map(ord, email))))[:6], "filevault": False,
                                "macos": "15.0", "software": [], "locked": False}
        elif mac is None:
            return 404, {"detail": "no Mac assigned"}
        elif command == "baseline":
            mac["filevault"] = True
        elif command == "update_os":
            mac["macos"] = data.MIN_MACOS
        elif command == "install":
            mac["software"] = list(value)
        elif command == "lock":
            mac["locked"] = True
        return 200, {"status": "acknowledged"}


def seed() -> Directory:
    d = Directory()
    for _, name, dept, status in data.ROSTER:
        role = data.ROLES[dept]
        for app in data.APPS:
            # Omar was offboarded by hand: Slack was missed.
            live = status == "active" or app == "slack"
            d.add(app, name, role[app] if live else [], active=live)
        d.macs[data.email(name)] = {"owner": name, "serial": "C02" + str(abs(sum(map(ord, name))))[:6], "filevault": True,
                                    "macos": data.MIN_MACOS, "software": role["software"], "locked": status != "active"}
    d.users["jira"][data.email("Priya Nair")]["groups"].add("jira-admins")
    d.macs[data.email("Tom Becker")]["filevault"] = False
    d.macs[data.email("Lena Ortiz")]["macos"] = "14.6"
    d.add("google", "Old Contractor", ["all-staff"])
    return d
