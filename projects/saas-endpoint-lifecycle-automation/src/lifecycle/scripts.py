"""Render a plan as runnable-looking scripts. Templates only: nothing here calls a real tenant."""

from __future__ import annotations

import ast

PY_CALL = {
    "create_user_staged": "okta('POST', '/api/v1/users?activate=false', {{'profile': {{'login': '{a}', 'email': '{a}'}}}})",
    "add_group": "okta('PUT', f'/api/v1/groups/{{gid(\"{b}\")}}/users/{{uid(\"{a}\")}}')",
    "remove_group": "okta('DELETE', f'/api/v1/groups/{{gid(\"{b}\")}}/users/{{uid(\"{a}\")}}')",
    "assign_sso_app": "okta('POST', f'/api/v1/apps/{{app_id(\"{b}\")}}/users', {{'id': uid('{a}')}})",
    "unassign_sso_app": "okta('DELETE', f'/api/v1/apps/{{app_id(\"{b}\")}}/users/{{uid(\"{a}\")}}')",
    "activate_user": "okta('POST', f'/api/v1/users/{{uid(\"{a}\")}}/lifecycle/activate?sendEmail=false')",
    "revoke_sessions": "okta('DELETE', f'/api/v1/users/{{uid(\"{a}\")}}/sessions')",
    "suspend_user": "okta('POST', f'/api/v1/users/{{uid(\"{a}\")}}/lifecycle/suspend')",
    "update_profile": "okta('POST', f'/api/v1/users/{{uid(\"{a}\")}}', {{'profile': {{'department': '{b}'}}}})",
    "set_manager": "okta('POST', f'/api/v1/users/{{uid(\"{a}\")}}', {{'profile': {{'manager': '{b}'}}}})",
}

PS_CALL = {
    "prestage_enrollment": "Add-MgGroupMember -GroupId (Get-MgGroup -Filter \"displayName eq 'autopilot-{b}'\").Id -DirectoryObjectId $user.Id",
    "assign_license": "Set-MgUserLicense -UserId '{a}' -AddLicenses @{{SkuId = $sku['{b}']}} -RemoveLicenses @()",
    "deactivate_user": "Set-MgUserLicense -UserId '{a}' -AddLicenses @() -RemoveLicenses $user.AssignedLicenses.SkuId",
    "retire_device": "Invoke-MgGraphRequest -Method POST -Uri \"/beta/deviceManagement/managedDevices/$id/retire\"",
    "lock_device": "Invoke-MgGraphRequest -Method POST -Uri \"/beta/deviceManagement/managedDevices/$id/remoteLock\"",
}


def _split(target: str) -> tuple[str, str]:
    a, _, b = target.partition(":")
    return a, b


def render(plan: dict) -> dict:
    py = ["import os, requests", "", "BASE = os.environ['OKTA_ORG_URL']",
          "H = {'Authorization': 'SSWS ' + os.environ['OKTA_TOKEN']}", "",
          "def okta(method, path, body=None):",
          "    r = requests.request(method, BASE + path, json=body, headers=H, timeout=30)",
          "    r.raise_for_status()",
          "    return r.json() if r.content else {}", "",
          "def uid(login): return okta('GET', f'/api/v1/users/{login}')['id']",
          "def gid(name): return okta('GET', f'/api/v1/groups?q={name}')[0]['id']",
          "def app_id(label): return okta('GET', f'/api/v1/apps?q={label}')[0]['id']", "",
          "def run():"]
    ps = ["Connect-MgGraph -Scopes 'User.ReadWrite.All','DeviceManagementManagedDevices.PrivilegedOperations.All'", ""]
    n_py = 0
    for s in plan["steps"]:
        a, b = _split(s["target"])
        tag = "  # held for approval" if s["held"] else ""
        if s["system"] == "okta" and s["action"] in PY_CALL:
            call = PY_CALL[s["action"]].format(a=a, b=b)
            py.append(f"    {call}{tag}")
            n_py += 1
        elif s["system"] in ("intune", "office365") and s["action"] in PS_CALL:
            ps.append(PS_CALL[s["action"]].format(a=a, b=b) + (tag.replace("  #", " #") if tag else ""))
    if not n_py:
        py.append("    pass")
    py += ["", "if __name__ == '__main__':", "    run()"]
    return {"python": "\n".join(py) + "\n", "powershell": "\n".join(ps) + "\n"}


def python_parses(src: str) -> bool:
    try:
        ast.parse(src)
        return True
    except SyntaxError:
        return False
