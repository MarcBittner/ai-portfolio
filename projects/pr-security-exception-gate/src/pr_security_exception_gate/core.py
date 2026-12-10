"""Deterministic gate: scanner findings + exception register -> merge verdict. The model only explains."""
import hashlib
import json
import re
from datetime import date, timedelta
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "data.json").read_text())
POLICY = DATA["policy"]
PRS = {p["id"]: p for p in DATA["prs"]}
CITE = re.compile(r"\[(F\d+)\]")
CONTROLS = {"dependency": "CC7.1 vulnerability management", "secret": "CC6.1 credential protection",
            "sast": "CC8.1 change management"}


def resolve_expiry(exc: dict, today: date) -> date | None:
    if exc.get("expires"):
        try:
            return date.fromisoformat(exc["expires"])
        except ValueError:
            return None
    if exc.get("expires_in_days") is not None:
        return today + timedelta(days=int(exc["expires_in_days"]))
    return None


def validate_exception(exc: dict, finding: dict, today: date) -> list[str]:
    problems = []
    owner = (exc.get("owner") or "").strip()
    if "@" not in owner:
        problems.append("no named owner (a person's email address is required)")
    if not (exc.get("reason") or "").strip():
        problems.append("no reason given")
    if not (exc.get("ticket") or "").strip():
        problems.append("no tracking ticket")
    exp = resolve_expiry(exc, today)
    limit = POLICY["max_exception_days"].get(finding["severity"], 90)
    if exp is None:
        problems.append("no expiry date")
    elif exp <= today:
        problems.append(f"expired on {exp.isoformat()}")
    elif (exp - today).days > limit:
        problems.append(f"expiry {(exp - today).days} days out; {finding['severity']} findings allow at most {limit}")
    if finding["kind"] == "secret" and finding.get("verified"):
        problems.append("a verified live secret cannot be excepted: rotate it and remove it from the code")
    return problems


def gate(pr_id: str, exceptions: list[dict], today: date | None = None) -> dict:
    today = today or date.today()
    pr = PRS[pr_id]
    by_finding = {e.get("finding"): e for e in exceptions}
    rows, blocking, excepted = [], [], []
    for i, f in enumerate(pr["findings"], 1):
        fid = f"F{i}"
        row = {"fid": fid, **f, "control": CONTROLS[f["kind"]], "exception": None}
        must_block = f["severity"] in POLICY["block_severities"] or f["kind"] == "secret"
        exc = by_finding.get(f["key"])
        if exc is not None:
            problems = validate_exception(exc, f, today)
            exp = resolve_expiry(exc, today)
            row["exception"] = {"owner": exc.get("owner", ""), "ticket": exc.get("ticket", ""),
                                "reason": exc.get("reason", ""), "expires": exp.isoformat() if exp else None,
                                "valid": not problems, "problems": problems}
        if not must_block:
            row["status"] = "warn"
        elif row["exception"] and row["exception"]["valid"]:
            row["status"] = "excepted"
            excepted.append(fid)
        else:
            row["status"] = "block"
            blocking.append(fid)
        rows.append(row)
    verdict = "fail" if blocking else ("pass-with-exceptions" if excepted else "pass")
    return {"pr": {k: pr[k] for k in ("id", "repo", "lang", "title", "author", "commit")}, "today": today.isoformat(),
            "verdict": verdict, "findings": rows, "blocking": blocking, "excepted": excepted}


class EvidenceLog:
    """Append-only, hash-chained record of every gate run (in memory; exported as JSON lines)."""

    def __init__(self, cap: int = 500):
        self.records: list[dict] = []
        self.cap = cap

    def append(self, res: dict, actor: str = "ci") -> dict:
        prev = self.records[-1]["hash"] if self.records else "0" * 16
        body = {"seq": (self.records[-1]["seq"] + 1) if self.records else 1, "date": res["today"],
                "pr": res["pr"]["id"], "repo": res["pr"]["repo"], "commit": res["pr"]["commit"], "actor": actor,
                "verdict": res["verdict"],
                "controls": sorted({f["control"] for f in res["findings"]}) or ["CC8.1 change management"],
                "findings": [{"fid": f["fid"], "id": f["id"], "severity": f["severity"], "status": f["status"]}
                             for f in res["findings"]],
                "exceptions": [{"fid": f["fid"], **f["exception"]} for f in res["findings"] if f["exception"]],
                "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        self.records.append(body)
        del self.records[:-self.cap]
        return body

    def verify_chain(self) -> bool:
        for i, r in enumerate(self.records):
            body = {k: v for k, v in r.items() if k != "hash"}
            if hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16] != r["hash"]:
                return False
            if i and r["prev"] != self.records[i - 1]["hash"]:
                return False
        return True


def offline_narrative(res: dict) -> str:
    if res["verdict"] == "pass":
        return "PASS: no blocking findings. The run is logged as evidence."
    if res["verdict"] == "pass-with-exceptions":
        ex = [f for f in res["findings"] if f["status"] == "excepted"]
        who = "; ".join(f"[{f['fid']}] owned by {f['exception']['owner']} until {f['exception']['expires']}" for f in ex)
        return f"PASS WITH EXCEPTIONS: {who}. The gate fails again on the day an exception expires."
    out = []
    for f in res["findings"]:
        if f["status"] != "block":
            continue
        if f["kind"] == "dependency":
            out.append(f"[{f['fid']}] {f['package']} {f['version']} has {f['id']} ({f['severity']}); upgrade to {f['fixed_in']}.")
        elif f["kind"] == "secret":
            out.append(f"[{f['fid']}] {f['detail']} Rotate the key, then load it from the secrets store.")
        else:
            out.append(f"[{f['fid']}] {f['detail']}")
        if f["exception"] and f["exception"]["problems"]:
            out.append(f"Exception rejected: {'; '.join(f['exception']['problems'])}.")
    return "FAIL: " + " ".join(out)


SYSTEM = (
    "You explain a failed security check to the author of a pull request, who may not be an engineer. "
    "Use only the failing findings given and cite them as [F1]-style ids. Reply with exactly two lines:\n"
    "WHY: one plain sentence citing the finding ids\nFIX: one concrete next step citing the finding id\n"
    "Example:\nWHY: [F1] is a library version with a known flaw that attackers can use.\n"
    "FIX: [F1] upgrade it to the fixed version shown."
)


def build_prompt(res: dict) -> str:
    lines = []
    for f in res["findings"]:
        if f["status"] == "block":
            what = f"{f.get('package', '')} {f.get('version', '')} {f['id']}".strip()
            lines.append(f"[{f['fid']}] {f['severity']} {f['kind']}: {what}. {f['detail']} File {f['file']}:{f['line']}")
    return f"{res['pr']['title']} ({res['pr']['repo']})\nVerdict from code: fail\nFailing findings:\n" + "\n".join(lines)


def verify(text: str, valid: set[str]) -> dict:
    cites = CITE.findall(text)
    bad = sorted({c for c in cites if c not in valid})
    if not cites:
        return {"valid": False, "reason": "no finding ids cited", "cites": []}
    if bad:
        return {"valid": False, "reason": f"cited ids that are not failing findings: {', '.join(bad)}", "cites": cites}
    return {"valid": True, "reason": "every cited id is a failing finding shown above", "cites": sorted(set(cites))}
