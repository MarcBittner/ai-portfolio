"""Finds outside access in a pasted Azure role assignment list or AWS authorization details."""
import json
import re

POWERFUL = {"owner", "contributor", "user access administrator", "role based access control administrator"}


class BadExport(Exception):
    pass


def azure(rows, own):
    found = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("roleDefinitionName"), str):
            raise BadExport("Each Azure row needs principalName and roleDefinitionName, as `az role assignment list --all -o json` prints them.")
        name = str(row.get("principalName") or "")
        kind = str(row.get("principalType") or "")
        low = name.lower()
        if not name:
            why = "The principal no longer resolves: a deleted or foreign identity still holds a role"
        elif kind == "ForeignGroup":
            why = "A group from another tenant"
        elif "#ext#" in low:
            why = "A guest account"
        elif "@" in low and low.rsplit("@", 1)[1] not in own:
            why = "Sign-in name outside your domains"
        else:
            continue
        role = row["roleDefinitionName"]
        found.append({"who": name or str(row.get("principalId") or "unknown"), "access": f"{role} on {row.get('scope') or 'unknown scope'}", "why": why, "high": role.lower() in POWERFUL})
    return found


def aws(roles, own):
    found = []
    for role in roles:
        doc = role.get("AssumeRolePolicyDocument") if isinstance(role, dict) else None
        if not isinstance(doc, dict):
            raise BadExport("Each AWS role needs RoleName and AssumeRolePolicyDocument, as `aws iam get-account-authorization-details` prints them.")
        statements = doc.get("Statement")
        for s in statements if isinstance(statements, list) else [statements]:
            if not isinstance(s, dict) or s.get("Effect") != "Allow":
                continue
            principal = s.get("Principal")
            values = principal.get("AWS", []) if isinstance(principal, dict) else [principal]
            for value in values if isinstance(values, list) else [values]:
                match = re.search(r"(?:^|::)(\d{12})(?::|$)", str(value))
                account = match.group(1) if match else None
                if value != "*" and (account is None or account in own):
                    continue
                external = "sts:ExternalId" in json.dumps(s.get("Condition", {}))
                admin = any(str(p.get("PolicyName")) in ("AdministratorAccess", "PowerUserAccess", "IAMFullAccess") for p in (role.get("AttachedManagedPolicies") or []) if isinstance(p, dict))
                who = "anyone" if value == "*" else f"account {account}"
                why = "Another AWS account can assume this role" + (" (with an external ID)" if external else " and no external ID is required")
                found.append({"who": who, "access": f"assume {role.get('RoleName', 'unnamed role')}", "why": why, "high": admin or value == "*"})
    return found


def read(text, own):
    """own: your sign-in domains and AWS account ids, separated by commas or spaces."""
    mine = {x.lower().lstrip("@") for x in re.split(r"[,\s]+", own) if x}
    if not text.strip():
        raise BadExport("Paste an export first, or fill in an example.")
    try:
        data = json.loads(text)
        if isinstance(data, list):
            cloud, found = "Azure", azure(data, mine)
        elif isinstance(data, dict) and isinstance(data.get("RoleDetailList"), list):
            cloud, found = "AWS", aws(data["RoleDetailList"], mine)
        else:
            raise BadExport("Expected an Azure role assignment list (a JSON array) or AWS authorization details (with RoleDetailList).")
    except (ValueError, RecursionError, TypeError):
        raise BadExport("This is not valid JSON of either export.") from None
    found.sort(key=lambda f: not f["high"])
    return {"cloud": cloud, "rows": len(data) if cloud == "Azure" else len(data["RoleDetailList"]), "found": found[:200], "total": len(found)}


EXAMPLES = {
    "azure": {"own": "example.org", "text": json.dumps([
        {"principalName": "platform-admins@example.org", "principalType": "Group", "roleDefinitionName": "Reader", "scope": "/subscriptions/0001"},
        {"principalName": "ops@provider-example.com", "principalType": "User", "roleDefinitionName": "Owner", "scope": "/subscriptions/0001"},
        {"principalName": "tech_provider-example.com#EXT#@example.org", "principalType": "User", "roleDefinitionName": "Virtual Machine Contributor", "scope": "/subscriptions/0001/resourceGroups/rg-avd"},
        {"principalName": "", "principalId": "9f0c-gone", "principalType": "ServicePrincipal", "roleDefinitionName": "Contributor", "scope": "/subscriptions/0001"},
    ], indent=1)},
    "aws": {"own": "111111111111", "text": json.dumps({"RoleDetailList": [
        {"RoleName": "provider-admin", "AssumeRolePolicyDocument": {"Statement": [{"Effect": "Allow", "Principal": {"AWS": "arn:aws:iam::222222222222:root"}, "Action": "sts:AssumeRole"}]}, "AttachedManagedPolicies": [{"PolicyName": "AdministratorAccess"}]},
        {"RoleName": "monitoring-read", "AssumeRolePolicyDocument": {"Statement": [{"Effect": "Allow", "Principal": {"AWS": "333333333333"}, "Action": "sts:AssumeRole", "Condition": {"StringEquals": {"sts:ExternalId": "abc"}}}]}},
        {"RoleName": "indexer", "AssumeRolePolicyDocument": {"Statement": [{"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"}, "Action": "sts:AssumeRole"}]}},
    ]}, indent=1)},
}
