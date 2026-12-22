"""Reconcile HR against the directory and turn the difference into ordered, idempotent steps."""

from .directory import ACCOUNTS, INSTANCE_ARN, PRIVILEGED, ROLES, STALE_DAYS, TODAY, Identity, from_record, key

EVENTS = ("leaver", "joiner", "mover", "review")


def stale_privileged(p: Identity) -> list[tuple[str, str]]:
    return [
        a for a in p.assignments
        if a[0] in PRIVILEGED and (TODAY - p.last_used.get(key(a), TODAY)).days > STALE_DAYS
    ]


def classify(p: Identity) -> str | None:
    ended = p.hr_status == "left" or (p.end_date is not None and p.end_date < TODAY)
    if ended:
        return "leaver" if p.exists and (p.enabled or p.groups or p.assignments) else None
    if p.hr_status == "joining" and not p.exists:
        return "joiner"
    groups, assignments = ROLES[p.role]
    if stale_privileged(p):
        return "review"
    if set(p.groups) != set(groups) or set(p.assignments) != set(assignments):
        return "mover"
    return None


def step(action: str, target: str, why: str) -> dict:
    return {"action": action, "target": target, "why": why}


def plan(p: Identity) -> list[dict]:
    event = classify(p)
    if event is None:
        return []
    if event == "leaver":
        why = f"HR end date {p.end_date}"
        steps = [step("disable_account", p.upn, why)] if p.enabled else []
        steps.append(step("revoke_sessions", p.upn, "sign the person out of live sessions"))
        steps += [step("remove_assignment", key(a), why) for a in p.assignments]
        steps += [step("remove_group", g, why) for g in p.groups]
        return steps
    if event == "review":
        return [
            step("remove_assignment", key(a), f"privileged and unused for over {STALE_DAYS} days")
            for a in stale_privileged(p)
        ]
    groups, assignments = ROLES[p.role]
    why = f"role model for {p.role}"
    steps = [step("create_account", p.upn, "HR shows a starter with no account")] if event == "joiner" else []
    # Removals first, so a mover never holds both roles at once.
    steps += [step("remove_assignment", key(a), why) for a in p.assignments if a not in assignments]
    steps += [step("remove_group", g, why) for g in p.groups if g not in groups]
    steps += [step("add_group", g, why) for g in groups if g not in p.groups]
    steps += [step("add_assignment", key(a), why) for a in assignments if a not in p.assignments]
    return steps


def needs_approval(steps: list[dict]) -> bool:
    return any(s["action"] == "add_assignment" and s["target"].split("@")[0] in PRIVILEGED for s in steps)


def apply(p: Identity, steps: list[dict]) -> None:
    for s in steps:
        action, target = s["action"], s["target"]
        if action == "create_account":
            p.exists, p.enabled, p.hr_status = True, True, "active"
        elif action == "disable_account":
            p.enabled = False
        elif action == "add_group" and target not in p.groups:
            p.groups.append(target)
        elif action == "remove_group" and target in p.groups:
            p.groups.remove(target)
        elif action in ("add_assignment", "remove_assignment"):
            permission_set, account = target.split("@")
            pair = (permission_set, account)
            if action == "add_assignment" and pair not in p.assignments:
                p.assignments.append(pair)
                p.last_used[target] = TODAY
            elif action == "remove_assignment" and pair in p.assignments:
                p.assignments.remove(pair)


def quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def powershell(p: Identity, steps: list[dict]) -> str:
    """Runbook text using Microsoft Graph PowerShell and AWS.Tools.SSOAdmin cmdlets."""
    lines = [
        ("#Requires -Modules Microsoft.Graph.Users, Microsoft.Graph.Users.Actions, Microsoft.Graph.Groups,"
         " AWS.Tools.SSOAdmin, AWS.Tools.IdentityStore"),
        "$ErrorActionPreference = 'Stop'",
        "Connect-MgGraph -Identity",
        f"$upn = {quote(p.upn)}",
    ]
    if any(s["action"] == "create_account" for s in steps):
        lines += [
            "$password = @{ password = [guid]::NewGuid().ToString(); forceChangePasswordNextSignIn = $true }",
            (f"New-MgUser -DisplayName {quote(p.name)} -UserPrincipalName $upn "
             f"-MailNickname {quote(p.upn.split('@')[0])} -AccountEnabled -PasswordProfile $password"),
        ]
    lines.append("$user = Get-MgUser -UserId $upn")
    if any(s["action"].endswith("assignment") for s in steps):
        lines += [
            f"$instance = {quote(INSTANCE_ARN)}",
            "$store = (Get-SSOADMNInstanceList | Where-Object InstanceArn -eq $instance).IdentityStoreId",
            "# The user reaches Identity Center by SCIM provisioning; wait for that sync before a first assignment.",
            ("$principal = (Get-IDSUserList -IdentityStoreId $store -Filter @{AttributePath='UserName';"
             " AttributeValue=$upn}).UserId"),
        ]
    for s in steps:
        action, target = s["action"], s["target"]
        if action == "disable_account":
            lines.append("Update-MgUser -UserId $user.Id -AccountEnabled:$false")
        elif action == "revoke_sessions":
            lines.append("Revoke-MgUserSignInSession -UserId $user.Id")
        elif action == "add_group":
            lines.append(f"$g = Get-MgGroup -Filter \"displayName eq {quote(target)}\"")
            lines.append("New-MgGroupMember -GroupId $g.Id -DirectoryObjectId $user.Id")
        elif action == "remove_group":
            lines.append(f"$g = Get-MgGroup -Filter \"displayName eq {quote(target)}\"")
            lines.append("Remove-MgGroupMemberByRef -GroupId $g.Id -DirectoryObjectId $user.Id")
        elif action.endswith("assignment"):
            permission_set, account = target.split("@")
            verb = "New" if action == "add_assignment" else "Remove"
            force = "" if verb == "New" else " -Force"
            lines.append(
                f"{verb}-SSOADMNAccountAssignment -InstanceArn $instance -PrincipalType USER -PrincipalId $principal"
                f" -TargetType AWS_ACCOUNT -TargetId {quote(ACCOUNTS[account])}"
                f" -PermissionSetArn (Get-PermissionSetArn $instance {quote(permission_set)}){force}"
            )
    if any(s["action"].endswith("assignment") for s in steps):
        helper = [
            "function Get-PermissionSetArn($instance, $name) {",
            "  Get-SSOADMNPermissionSetList -InstanceArn $instance | Where-Object {",
            "    (Get-SSOADMNPermissionSet -InstanceArn $instance -PermissionSetArn $_).Name -eq $name }",
            "}",
        ]
        lines[2:2] = helper
    return "\n".join(lines) + "\n"


def lambda_handler(event: dict, context: object = None) -> dict:
    """AWS Lambda handler: {"identity": record} in, its plan and runbook out. Changes nothing."""
    p = from_record(event["identity"])
    steps = plan(p)
    return {
        "id": p.id,
        "event": classify(p),
        "steps": steps,
        "needs_approval": needs_approval(steps),
        "runbook": powershell(p, steps) if steps else "",
    }
