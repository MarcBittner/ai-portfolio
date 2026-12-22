"""Ask Jamf to reinstall its own agent on a Mac that answers MDM but stopped checking in."""
import json
import os
import urllib.request


def redeploy(computer_id: int) -> dict:
    req = urllib.request.Request(
        f"{os.environ['JAMF_URL']}/api/v1/jamf-management-framework/redeploy/{int(computer_id)}",
        method="POST",
        headers={"Authorization": f"Bearer {os.environ['JAMF_TOKEN']}", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)
