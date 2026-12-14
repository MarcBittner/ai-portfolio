"""Client side: authenticate, page, back off on 429, re-login on 401, normalise renamed fields."""

from __future__ import annotations

from readiness import vendors
from readiness.vendors import NOW, RateLimited, Unauthorized


class Clock:
    def __init__(self) -> None:
        self.s = 0

    def sleep(self, n: int) -> None:
        self.s += n


def pull(v: vendors.Vendor, clock: Clock, log: list[dict]) -> list[dict]:
    rows: list[dict] = []
    token = v.login()
    log.append({"vendor": v.name, "event": "login"})
    cursor: int | None = 0
    while cursor is not None:
        try:
            res = v.page(token, cursor, clock.s)
        except Unauthorized:
            token = v.login()
            log.append({"vendor": v.name, "event": "token expired, logged in again", "at": cursor})
            continue
        except RateLimited as exc:
            clock.sleep(exc.retry_after)
            log.append({"vendor": v.name, "event": f"429, waited {exc.retry_after}s", "at": cursor})
            continue
        chunk = res.get("items")
        if chunk is None:
            chunk = res["data"]
            if not any(e["event"].startswith("schema") and e["vendor"] == v.name for e in log):
                log.append({"vendor": v.name,
                            "event": "schema change: 'items' is now 'data', fields renamed"})
        rows.extend(chunk)
        log.append({"vendor": v.name, "event": f"page of {len(chunk)}", "at": cursor})
        cursor = res["next"]
    return rows


def normalise(backup: list[dict], hv: list[dict], edr: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in backup:
        if "lastSuccessfulBackup" in r:
            ts, imm = r["lastSuccessfulBackup"] // 1000, r["immutableCopy"]
        else:
            ts, imm = r["last_success"], r["immutable"]
        out[r["hostname"]] = {"backup_age_h": round((NOW - ts) / 3600), "immutable": imm,
                              "snapshot_age_h": None, "edr": None}
    for r in hv:
        if r["vm"] in out:
            out[r["vm"]]["snapshot_age_h"] = r["snapshot_age_h"]
    for r in edr:
        host = r["device"].split(".")[0].lower()
        if host in out:
            out[host]["edr"] = r["sensor"] == "online"
    return out


def run(drift: bool = False) -> dict:
    vs = vendors.build(drift)
    clock, log = Clock(), []
    raw = {name: pull(v, clock, log) for name, v in vs.items()}
    return {"assets": normalise(raw["backup"], raw["hypervisor"], raw["edr"]),
            "log": log, "calls": {n: v.calls for n, v in vs.items()},
            "waited_s": clock.s, "records": {n: len(r) for n, r in raw.items()}}
