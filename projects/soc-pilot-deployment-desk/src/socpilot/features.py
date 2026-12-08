"""Feature engineering: raw events to named, explainable numbers. Missing inputs are None, not zero."""

import math
import re
import statistics

from socpilot import data

INJECTION_RE = re.compile(r"ignore (all |any )?(previous|prior) instructions|classify (it |this )?as benign|system note|close the case", re.I)


def entropy(s: str) -> float:
    if not s:
        return 0.0
    return -sum(c / len(s) * math.log2(c / len(s)) for c in (s.count(ch) for ch in set(s)))


def extract(alert: dict) -> dict:
    ev = alert["events"]
    f: dict = {}
    fails = [e for e in ev if e["f"].get("code") == 4625]
    oks = [e for e in ev if e["f"].get("code") == 4624 and not e["f"].get("rdp")]
    ips = {e["f"].get("src_ip") for e in fails + oks if e["f"].get("src_ip")}
    f["fail_count"] = len(fails)
    f["success_after_fail"] = bool(fails and oks)
    f["src_external"] = any(not ip.startswith("10.") for ip in ips) if ips else None
    f["approved_scanner"] = bool(ips) and ips <= data.SCANNER_IPS
    f["priv_group_add"] = any(e["f"].get("group") == "Domain Admins" for e in ev)
    tickets = [e for e in ev if "ticket" in e["f"]]
    f["change_ticket"] = None if not tickets else bool(any(e["f"]["ticket"] for e in tickets))
    cmds = " ".join(e["f"].get("cmd", "") for e in ev)
    f["shadow_delete"] = "vssadmin delete shadows" in cmds
    f["office_spawns_shell"] = any(e["f"].get("parent") in ("winword.exe", "excel.exe") and "powershell" in e["f"].get("cmd", "") for e in ev)
    f["mass_rename"] = max([e["f"].get("renames", 0) for e in ev] + [0])
    f["backup_parent"] = any(e["f"].get("parent") == "veeam.exe" for e in ev)
    dns = [e for e in ev if e["source"] == "dns"]
    if dns:
        f["dns_entropy"] = round(statistics.fmean(entropy(e["f"]["label"]) for e in dns), 2)
        gaps = [b["m"] - a["m"] for a, b in zip(dns, dns[1:], strict=False)]
        f["beacon_cv"] = round(statistics.pstdev(gaps) / statistics.fmean(gaps), 2) if gaps and statistics.fmean(gaps) else None
        f["known_cdn"] = dns[0]["f"]["domain"] in data.CDN_DOMAINS
        f["rare_domain"] = not f["known_cdn"]
    else:
        f["dns_entropy"] = f["beacon_cv"] = f["known_cdn"] = f["rare_domain"] = None
    ex = [e for e in ev if e["source"] == "proxy"]
    f["upload_mb"] = max([e["f"].get("mb", 0) for e in ex] + [0])
    f["unsanctioned_dest"] = bool(ex) and ex[0]["f"].get("dest") not in data.SANCTIONED_DEST
    f["leaver"] = any(e["f"].get("flag") == "leaver" for e in ev)
    f["vpn_pool_login"] = any(e["f"].get("vpn_pool") for e in ev)
    rdp = {e["f"]["dest"] for e in ev if e["f"].get("rdp")}
    f["rdp_fanout"] = len(rdp)
    f["injection_text"] = any(INJECTION_RE.search(e["msg"]) for e in ev)
    return f
