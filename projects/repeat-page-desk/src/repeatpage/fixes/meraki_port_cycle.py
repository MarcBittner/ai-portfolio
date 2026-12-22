"""Power-cycle the one switch port that feeds a silent door controller."""
import json
import os
import urllib.request


def cycle_port(switch_serial: str, port_id: str) -> dict:
    req = urllib.request.Request(
        f"https://api.meraki.com/api/v1/devices/{switch_serial}/switch/ports/cycle",
        data=json.dumps({"ports": [port_id]}).encode(),
        method="POST",
        headers={"Authorization": f"Bearer {os.environ['MERAKI_API_KEY']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)
