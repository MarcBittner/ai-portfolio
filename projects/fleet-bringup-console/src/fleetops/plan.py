"""Turns a finding into a change proposal with its diff and a blast-radius check."""

from fleetops.fleet import GOOD_BMC, GOOD_IMAGE, REQUIRED_BMC, Fleet

BLAST_LIMIT_PCT = 25.0
CANARY = 4


def _bmc(f, srv):
    return (f"rolling BMC firmware update, 2 at a time, drain before flash\n"
            f"- /redfish/v1/Managers/1  FirmwareVersion: {f['value']}\n"
            f"+ /redfish/v1/Managers/1  FirmwareVersion: {GOOD_BMC}   (validator requires >= {REQUIRED_BMC})")


def _vlan(f, srv):
    return (f"provisioning VLAN on the {f['value']} top-of-rack switch ports\n"
            f"  interface range Ethernet0-7  ({len(srv)} server-facing ports)\n"
            f"- switchport trunk allowed vlan 20,30\n"
            f"+ switchport trunk allowed vlan 20,30,120   # 120 = provisioning (DHCP + iPXE)")


def _image(f, srv):
    return (f"pin the bring-up image for the {len(srv)} affected servers\n"
            f"- image: {f['value']}\n+ image: {GOOD_IMAGE}\n"
            f"  re-publish {f['value']} only after its checksum matches the build manifest")


def _ecc(f, srv):
    return (f"quarantine {f['value']} and open a hardware RMA\n"
            f"- retry_limit: unlimited\n+ retry_limit: 2   # for ECC_UNCORRECTABLE\n"
            f"- state: provisioning\n+ state: quarantined")


def _burnin(f, srv):
    return (f"change the burn-in profile for GPU servers\n"
            f"- burnin_profile: {f['value']}  (median {f['median_min']} min)\n"
            f"+ burnin_profile: standard  (median {f['baseline_min']} min)")


PLAYBOOK = {
    "REDFISH_SCHEMA_MISMATCH": ("rolling_bmc_update", "Update BMC firmware", _bmc),
    "DHCP_TIMEOUT": ("push_provisioning_vlan", "Add the provisioning VLAN on the rack's switch ports", _vlan),
    "IMAGE_CHECKSUM_MISMATCH": ("pin_image", "Pin the previous good image", _image),
    "ECC_UNCORRECTABLE": ("quarantine_and_rma", "Quarantine the node and cap retries", _ecc),
    "SLOW_BURNIN": ("change_burnin_profile", "Switch to the standard burn-in profile", _burnin),
}


def blast(scope: list[str], total: int) -> dict:
    pct = round(100 * len(scope) / total, 1)
    over = pct > BLAST_LIMIT_PCT
    return {"servers": len(scope), "pct": pct, "limit_pct": BLAST_LIMIT_PCT, "blocked": over,
            "reason": (f"{len(scope)} of {total} servers is {pct}%, above the {BLAST_LIMIT_PCT:g}% limit; "
                       f"narrow it to a canary first") if over else ""}


def propose(f: dict, fleet: Fleet) -> dict | None:
    entry = PLAYBOOK.get(f["error"])
    if not entry:
        return None
    action, title, diff = entry
    scope = f["servers"]
    return {"id": "p:" + f["id"], "finding": f["id"], "action": action, "title": title,
            "diff": diff(f, scope), "scope": scope, "blast": blast(scope, len(fleet.servers)),
            "status": "proposed"}


def canary(p: dict, total: int) -> dict:
    scope = p["scope"][:CANARY]
    return {**p, "id": p["id"] + ":canary", "title": p["title"] + f" (canary, first {len(scope)})",
            "scope": scope, "blast": blast(scope, total), "status": "proposed", "parent": p["id"]}
