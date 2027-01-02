"""Writes made-up accounts in the shape of the real exports: Resource Graph rows, role assignments,
directory objects, sign-in rows, flow log rows and GitHub repositories. Used by the made-up company
and by the test companies; the finder never imports it."""

import uuid
from datetime import datetime, timedelta

TODAY = datetime(2027, 1, 11, 8, 0)
OFFICE_EGRESS = "203.0.113.40"
OFFICE_RANGE = "10.40.8.0/24"
GITHUB_IP = "192.0.2.15"

ROLE_NAMES = (
    "Reader", "Contributor", "Owner", "Storage Blob Data Reader", "Storage Blob Data Contributor",
    "Key Vault Secrets User", "Website Contributor", "SQL DB Contributor", "pg_read_all_data", "pg_write_all_data",
    "Azure Kubernetes Service RBAC Writer", "Campsite Operator",
)


def gid(*parts: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "made-up/" + "/".join(parts)))


def role_id(name: str) -> str:
    return gid("roledefinition", name)


def stamp(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


class Exports:
    def __init__(self, company: str):
        self.company = company
        self.accounts: dict[str, dict] = {}
        self.resources: list[dict] = []
        self.assignments: list[dict] = []
        self.definitions: list[dict] = []
        self.principals: list[dict] = []
        self.applications: list[dict] = []
        self.groups: list[dict] = []
        self.users: list[dict] = []
        self.signins: list[dict] = []
        self.flows: list[dict] = []
        self.repos: list[dict] = []
        self.costs: list[dict] = []
        self.database_grants: list[dict] = []
        self._by_key: dict[str, dict] = {}
        self._ips = 0

    def account(self, key: str, name: str, main: bool = False) -> None:
        self.accounts[key] = {
            "key": key, "name": name, "main": main,
            "tenantId": gid(self.company, "tenant", key),
            "subscriptionId": gid(self.company, "subscription", key),
        }

    def _ip(self) -> str:
        self._ips += 1
        return f"198.51.100.{self._ips}"

    def resource(self, account: str, key: str, rtype: str, title: str, owner: str, *, matters: str = "staff",
                 cost: int = 0, identity: str = "", properties: dict | None = None, kind: str = "",
                 runs: bool = False) -> dict:
        acc = self.accounts[account]
        rg = f"rg-{account}"
        row = {
            "id": f"/subscriptions/{acc['subscriptionId']}/resourceGroups/{rg}/providers/{rtype}/{key}",
            "name": key, "type": rtype.lower(), "kind": kind,
            "tenantId": acc["tenantId"], "subscriptionId": acc["subscriptionId"], "resourceGroup": rg,
            "location": "eastus2",
            "tags": {"service": title, "owner": owner, "matters": matters},
            "properties": dict(properties or {}),
        }
        if runs:
            row["properties"]["outboundIpAddresses"] = self._ip()
        if identity:
            pid = gid(self.company, "mi", account, key)
            row["identity"] = {"type": identity, "principalId": pid, "tenantId": acc["tenantId"]}
            self.principals.append({
                "id": pid, "appId": gid(self.company, "miapp", account, key), "displayName": key,
                "servicePrincipalType": "ManagedIdentity", "tenantId": acc["tenantId"],
                "appOwnerOrganizationId": acc["tenantId"],
            })
        self.resources.append(row)
        self._by_key[key] = row
        if cost:
            self.costs.append({"resourceId": row["id"], "costInBillingCurrency": cost, "billingCurrency": "USD",
                               "month": "2026-12"})
        return row

    def res(self, key: str) -> dict:
        return self._by_key[key]

    def app(self, key: str, home: str, display: str, *, secret_ends: str = "2027-12-31",
            federated: list[str] | None = None) -> dict:
        row = {
            "key": key, "id": gid(self.company, "appobject", key), "appId": gid(self.company, "app", key),
            "displayName": display, "tenantId": self.accounts[home]["tenantId"],
            "passwordCredentials": [] if federated else [{"endDateTime": secret_ends + "T00:00:00Z"}],
            "federatedIdentityCredentials": [
                {"issuer": "https://token.actions.githubusercontent.com", "subject": s} for s in federated or []],
        }
        self.applications.append(row)
        return row

    def service_principal(self, app: dict, account: str) -> str:
        tenant = self.accounts[account]["tenantId"]
        pid = gid(self.company, "sp", app["appId"], account)
        if not any(p["id"] == pid for p in self.principals):
            self.principals.append({
                "id": pid, "appId": app["appId"], "displayName": app["displayName"],
                "servicePrincipalType": "Application", "tenantId": tenant,
                "appOwnerOrganizationId": app["tenantId"],
            })
        return pid

    def user(self, account: str, key: str, name: str) -> str:
        uid = gid(self.company, "user", key)
        if not any(u["id"] == uid for u in self.users):
            self.users.append({"id": uid, "displayName": name, "tenantId": self.accounts[account]["tenantId"]})
        return uid

    def group(self, account: str, key: str, name: str, members: list[str]) -> str:
        grp = gid(self.company, "group", account, key)
        self.groups.append({"id": grp, "displayName": name, "members": members,
                            "tenantId": self.accounts[account]["tenantId"]})
        return grp

    def grant(self, principal_id: str, ptype: str, role: str, target: str, *, scope: str = "resource",
              shout: bool = False) -> None:
        row = self.res(target)
        full = row["id"]
        if role.startswith("pg_"):
            # Rights inside PostgreSQL are database roles, not Azure role assignments.
            who = next(p["displayName"] for p in self.principals if p["id"] == principal_id)
            self.database_grants.append({"serverId": full, "objectId": principal_id, "principalName": who,
                                         "memberOf": role, "tenantId": row["tenantId"]})
            return
        where = {"resource": full, "group": full.split("/providers/")[0],
                 "subscription": full.split("/resourceGroups/")[0]}[scope]
        if shout:
            where = where.upper()
        self.assignments.append({
            "principalId": principal_id, "principalType": ptype, "roleDefinitionName": role,
            "roleDefinitionId": role_id(role), "scope": where, "tenantId": row["tenantId"],
        })

    def signin(self, principal_id: str, when: datetime, *, account: str, ip: str, agent: str = "",
               user: bool = False, error: int = 0, resource: str = "") -> None:
        p = next((p for p in self.principals if p["id"] == principal_id), None)
        self.signins.append({
            "createdDateTime": stamp(when),
            "signInEventTypes": ["interactiveUser" if user else (
                "managedIdentity" if p and p["servicePrincipalType"] == "ManagedIdentity" else "servicePrincipal")],
            "userId" if user else "servicePrincipalId": principal_id,
            "appId": p["appId"] if p else "",
            "resourceTenantId": self.accounts[account]["tenantId"],
            "resourceDisplayName": resource, "ipAddress": ip, "userAgent": agent,
            "status": {"errorCode": error},
        })

    def every(self, principal_id: str, pattern: str, *, account: str, ip: str, agent: str = "",
              hour: int = 2) -> None:
        """Sign-ins of the last 30 days, as a program with this habit would leave them."""
        start = TODAY - timedelta(days=30)
        for d in range(31):
            day = (start + timedelta(days=d)).replace(hour=0, minute=0)
            times = {
                "constant": [day.replace(hour=h) for h in (3, 9, 15, 21)],
                "nightly": [day.replace(hour=hour)],
                "release": [day.replace(hour=14)] if day.weekday() == 1 else [],
                "monthly": [day.replace(hour=6)] if day.day == 1 else [],
            }[pattern]
            for t in times:
                if t <= TODAY:
                    self.signin(principal_id, t, account=account, ip=ip, agent=agent)

    def endpoint(self, account: str, target: str, ip: str) -> None:
        self.resource(account, f"pe-{target}", "Microsoft.Network/privateEndpoints", "", "", properties={
            "ipAddress": ip, "privateLinkServiceId": self.res(target)["id"]})

    def office(self, account: str) -> None:
        self.resource(account, "office-gateway", "Microsoft.Network/localNetworkGateways", "", "", properties={
            "gatewayIpAddress": OFFICE_EGRESS, "localNetworkAddressSpace": {"addressPrefixes": [OFFICE_RANGE]}})

    def flow(self, account: str, when: datetime, src: str, dst: str, *, port: int = 443, state: str = "B") -> None:
        ms = int((when - datetime(1970, 1, 1)).total_seconds() * 1000)
        self.flows.append({
            "time": stamp(when), "tenantId": self.accounts[account]["tenantId"],
            "flowTuple": f"{ms},{src},{dst},52110,{port},6,I,{state},NX,0,0,0,0",
        })

    def repo(self, name: str, *, archived: bool = False, deploys: str = "") -> None:
        envs = [{"name": "prod", "protection_rules": [{"type": "required_reviewers"}]}]
        self.repos.append({"full_name": name, "archived": archived, "environments": envs if deploys else [],
                           "deploys_to": self.res(deploys)["id"] if deploys else ""})

    def dump(self) -> dict:
        apps = [{k: v for k, v in a.items() if k != "key"} for a in self.applications]
        return {
            "accounts": list(self.accounts.values()), "resources": self.resources,
            "roleAssignments": self.assignments, "roleDefinitions": self.definitions,
            "servicePrincipals": self.principals, "applications": apps, "groups": self.groups,
            "users": self.users, "signIns": self.signins, "flowLogs": self.flows, "github": self.repos,
            "costs": self.costs, "databaseGrants": self.database_grants,
        }
