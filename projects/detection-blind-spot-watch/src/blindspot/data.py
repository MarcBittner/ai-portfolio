"""One invented day of telemetry for three customers. Every event carries a per-feed sequence
number, and each sensor reports the last number it sent, so loss can be counted."""

CUSTOMERS = {"clinic": "Clinic group", "lawfirm": "Law firm", "builder": "Builder"}
FEEDS = {"endpoint": "Endpoint", "identity": "Identity", "cloud": "Cloud audit"}
LENGTH = 60

BACKUP = {"process": "vaultsync.exe", "signer": "Vaultsync Ltd", "path": "C:\\Program Files\\Vaultsync\\", "target": "lsass.exe"}


def _filler(feed: str, i: int) -> dict:
    if feed == "endpoint":
        return {"type": "process_access", "host": f"ws-{i % 7:02d}", "process": "chrome.exe", "signer": "Google LLC", "path": "C:\\Program Files\\Google\\", "target": "gpu-process"}
    if feed == "identity":
        return {"type": "sign_in", "user": f"user{i % 9}", "result": "success"}
    return {"type": "api_call", "user": "deploy-bot", "action": "DescribeInstances"}


def day() -> list[dict]:
    """Everything the sensors sent, in the order they sent it."""
    events = {(c, f): [_filler(f, i) for i in range(LENGTH)] for c in CUSTOMERS for f in FEEDS}
    # Credential dumping on the builder, inside the block the queue later drops.
    events[("builder", "endpoint")][33] = {"type": "process_access", "host": "ws-04", "process": "rundll32.exe", "signer": "Microsoft Windows", "path": "C:\\Users\\Public\\", "target": "lsass.exe"}
    # MFA push fatigue on the law firm, after the identity vendor renamed a field.
    for i, outcome in zip(range(44, 50), ["denied"] * 5 + ["success"], strict=True):
        events[("lawfirm", "identity")][i] = {"type": "mfa_push", "user": "p.alvarez", "result": outcome}
    # Cloud logging switched off at the clinic, after the connector stopped delivering.
    events[("clinic", "cloud")][55] = {"type": "api_call", "user": "temp-contractor", "action": "StopLogging"}
    # The nightly backup tool reads LSASS on every customer server: the SOC's false positives.
    for c in CUSTOMERS:
        for i in (5, 17, 51):
            events[(c, "endpoint")][i] = {"type": "process_access", "host": f"srv-{c[:3]}", **BACKUP}
    return [{"customer": c, "feed": f, "seq": i + 1, **e} for (c, f), rows in events.items() for i, e in enumerate(rows)]
