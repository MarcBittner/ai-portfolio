"""One invented day of raw logs from four tools, each in its own shape. `truth` is the answer key:
it is stripped before normalisation and only used to score the rules."""


def _hm(m: int) -> str:
    return f"2026-03-04T{m // 60:02d}:{m % 60:02d}:00Z"


def edr(eid, m, host, user, image, parent, cmd, truth=""):
    return {
        "source": "edr",
        "truth": truth,
        "raw": {"event_id": eid, "timestamp": _hm(m), "ComputerName": host, "UserName": user, "ImageFileName": image, "ParentBaseFileName": parent, "CommandLine": cmd},
    }


def zeek(eid, m, orig, resp, port, query="", sent=900, truth=""):
    r = {"uid": eid, "ts": _hm(m), "id.orig_h": orig, "id.resp_h": resp, "id.resp_p": port, "orig_bytes": sent}
    if query:
        r["query"] = query
    return {"source": "ndr", "truth": truth, "raw": r}


def trail(eid, m, user, ip, name, error="", truth=""):
    r = {"eventID": eid, "eventTime": _hm(m), "userIdentity": {"userName": user}, "sourceIPAddress": ip, "eventName": name}
    if error:
        r["errorCode"] = error
    return {"source": "cloud", "truth": truth, "raw": r}


def idp(eid, m, user, ip, outcome, truth=""):
    return {"source": "idp", "truth": truth, "raw": {"uuid": eid, "published": _hm(m), "actor": {"alternateId": user}, "client": {"ipAddress": ip}, "outcome": {"result": outcome}}}


ENC = "powershell.exe -NoP -W Hidden -enc SQBFAFgAIAAoAE4AZQB3AC0A"


def day() -> list[dict]:
    ev = []
    users = ["ana", "ben", "cho", "dev", "eli", "fay", "gus", "hal"]
    for i, u in enumerate(users):
        ev.append(idp(f"i-ok{i}", 480 + i * 7, u, f"10.20.0.{10 + i}", "SUCCESS"))
        ev.append(edr(f"e-ok{i}", 500 + i * 11, f"WS-{u.upper()}", u, "chrome.exe", "explorer.exe", "chrome.exe --restore-last-session"))
        ev.append(zeek(f"n-ok{i}", 505 + i * 13, f"10.20.0.{10 + i}", "93.184.216.34", 443))
        ev.append(zeek(f"n-dns{i}", 506 + i * 13, f"10.20.0.{10 + i}", "10.20.0.2", 53, "mail.example.com"))
        ev.append(trail(f"c-ok{i}", 520 + i * 17, u, "10.20.0.5", "DescribeInstances"))
    # Password spray from one address, then one account gets in.
    for i, u in enumerate(users[:6]):
        ev.append(idp(f"i-spray{i}", 600 + i, u, "203.0.113.66", "FAILURE", "T1110.003"))
    ev.append(idp("i-in", 608, "fay", "203.0.113.66", "SUCCESS", "T1110.003"))
    # Office gateway: one user mistyping, and a Monday of shared-NAT failures from two people.
    ev += [idp(f"i-typo{i}", 540 + i, "gus", "198.51.100.7", "FAILURE") for i in range(4)]
    ev.append(idp("i-typo9", 546, "hal", "198.51.100.7", "FAILURE"))
    ev.append(edr("e-ps", 620, "WS-FAY", "fay", "powershell.exe", "winword.exe", ENC, "T1059.001"))
    ev += [edr(f"e-deploy{i}", 300 + i * 90, f"SRV-APP{i}", "svc-deploy", "powershell.exe", "ccmexec.exe", ENC) for i in range(5)]
    ev.append(edr("e-dump", 634, "WS-FAY", "fay", "rundll32.exe", "powershell.exe", "rundll32.exe C:\\Windows\\System32\\comsvcs.dll, MiniDump 612 C:\\Temp\\l.dmp full", "T1003.001"))
    ev.append(edr("e-av", 410, "SRV-APP1", "svc-deploy", "rundll32.exe", "services.exe", "rundll32.exe shell32.dll,Control_RunDLL"))
    for i in range(14):
        chunk = f"{i:02d}a9f3c1e7b2d4068f5ac19e3b7d20c4f6a8e1b3d5"
        ev.append(zeek(f"n-tun{i}", 640 + i, "10.20.0.15", "10.20.0.2", 53, f"{chunk}.t.badcdn.test", 210, "T1071.004"))
    ev += [zeek(f"n-cdn{i}", 400 + i, "10.20.0.11", "10.20.0.2", 53, f"d{i}111111abcdef8.cloudfront.net") for i in range(3)]
    ev.append(zeek("n-smb", 662, "10.20.0.15", "10.20.1.40", 445, sent=48_000_000, truth="T1021.002"))
    ev.append(zeek("n-backup", 120, "10.20.1.9", "10.20.1.40", 445, sent=900_000_000))
    ev.append(trail("c-key", 671, "fay", "203.0.113.66", "CreateAccessKey", truth="T1098.001"))
    ev.append(trail("c-rotate", 180, "svc-rotate", "10.20.1.3", "CreateAccessKey"))
    ev.append(trail("c-stop", 676, "fay", "203.0.113.66", "StopLogging", truth="T1562.008"))
    ev.append(trail("c-denied", 200, "ben", "10.20.0.11", "StopLogging", "AccessDenied"))
    # A shipper bug: no user field, so this record cannot be normalised.
    ev.append({"source": "cloud", "truth": "", "raw": {"eventID": "c-broken", "eventTime": _hm(300), "eventName": "ListBuckets"}})
    return sorted(ev, key=lambda e: str(e["raw"].get("timestamp") or e["raw"].get("ts") or e["raw"].get("eventTime") or e["raw"].get("published")))
