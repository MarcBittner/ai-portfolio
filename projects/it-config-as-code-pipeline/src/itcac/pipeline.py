"""Shared state: what Git says, what the consoles say, drift between them, approvals and a hash-chained log."""
import hashlib
import json
import threading

from itcac import estate, review


class Refused(Exception):
    pass


class Pipeline:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.git = dict(estate.GIT)
        self.live = dict(estate.GIT) | {k: v for k, (v, _) in estate.CONSOLE_EDITS.items()}
        self.log: list[dict] = []

    def _record(self, who: str, what: str) -> None:
        prev = self.log[-1]["hash"] if self.log else "0" * 12
        body = {"n": len(self.log) + 1, "who": who, "what": what, "prev": prev}
        self.log.append(body | {"hash": hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]})

    def log_intact(self) -> bool:
        prev = "0" * 12
        for e in self.log:
            body = {k: e[k] for k in ("n", "who", "what", "prev")}
            if e["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12] != e["hash"]:
                return False
            prev = e["hash"]
        return True

    def merge(self, pr: dict, approvers: list[str]) -> dict:
        with self.lock:
            result = review.run(pr, self.git)
            if result["verdict"] == "block":
                raise Refused("a blocked pull request cannot be merged")
            if pr["author"] in approvers:
                raise Refused("the author cannot approve their own change")
            # An owner who wrote the change cannot sign it off, so any other platform owner stands in.
            needed = [r for r in result["reviewers"] if r != pr["author"]]
            if not needed:
                needed_ok = any(a in estate.OWNERS.values() for a in approvers)
            else:
                needed_ok = all(r in approvers for r in needed)
            if not needed_ok:
                raise Refused(f"needs approval from {', '.join(needed) or 'another platform owner'}")
            if result["verdict"] == "stage":
                self._record(approvers[0], f"pilot ring only: {'; '.join(result['plan'])}; first {result['impacts'][0]['first']}")
                return {"applied": "pilot", "next": [i["first"] for i in result["impacts"]]}
            self.git.update(pr["changes"])
            self.live.update(pr["changes"])
            self._record(approvers[0], f"merged and applied: {'; '.join(result['plan'])}")
            return {"applied": "all", "next": []}

    def drift(self) -> list[dict]:
        out = []
        for key, want in self.git.items():
            have = self.live[key]
            if have == want:
                continue
            why = review.security(key, have, want)
            out.append({"setting": key, "label": estate.SETTINGS[key]["label"], "platform": key.split(".")[0], "git": want, "live": have,
                        "severity": "high" if why else "review",
                        "risk": why or "live is different from Git but not weaker than the baseline; decide which one is right",
                        "source": estate.CONSOLE_EDITS.get(key, (None, "unknown"))[1]})
        return sorted(out, key=lambda d: d["severity"] != "high")

    def revert(self, key: str, who: str) -> None:
        with self.lock:
            if self.live.get(key) == self.git.get(key):
                raise Refused("that setting has not drifted")
            self._record(who, f"reverted {key} in the console to Git value {self.git[key]}")
            self.live[key] = self.git[key]

    def adopt_pr(self, key: str) -> dict:
        if self.live.get(key) == self.git.get(key):
            raise Refused("that setting has not drifted")
        return {"title": f"Adopt console change to {key}", "author": "drift-bot", "changes": {key: self.live[key]},
                "rollback": f"Revert this commit; the pipeline restores {self.git[key]}."}


def expiry() -> list[dict]:
    out = []
    for c in estate.CERTS:
        status = "urgent" if c["days"] <= c["lead"] // 2 else "renew_now" if c["days"] <= c["lead"] else "ok"
        gaps = [g for g, missing in (("no owner", not c["owner"]), ("no runbook", not c["runbook"])) if missing]
        out.append(c | {"status": status, "gaps": gaps})
    return sorted(out, key=lambda c: c["days"])
