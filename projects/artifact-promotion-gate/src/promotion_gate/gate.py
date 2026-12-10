"""The promotion policy. Every decision here is code; no model output reaches it unapproved."""

from __future__ import annotations

import datetime as dt

from . import releases, sign

TODAY = dt.date(2026, 12, 1)
KEY = sign.new_key()
COPYLEFT = {"AGPL-3.0", "GPL-3.0", "GPL-2.0"}
SLA_DAYS = {"critical": 7, "high": 30, "medium": 90}
MAX_EXCEPTION_DAYS = {"critical": 14, "high": 30, "medium": 90}
BLOCKING = {"critical", "high"}
APPROVERS = {"appsec"}
SLSA = "https://slsa.dev/provenance/v1"
CYCLONEDX = "https://cyclonedx.org/bom"
STATUSES = {"not_affected", "affected", "under_investigation"}
JUSTIFICATIONS = {
    "component_not_present",
    "vulnerable_code_not_present",
    "vulnerable_code_not_in_execute_path",
    "vulnerable_code_cannot_be_controlled_by_adversary",
    "inline_mitigations_already_exist",
}


class Refused(ValueError):
    pass


def sbom(name: str) -> dict:
    r = releases.RELEASES[name]
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.5",
        "metadata": {"component": {"name": name, "version": r["version"]}},
        "components": [
            {"type": "library", "name": c["name"], "version": c["version"],
             "licenses": [{"license": {"id": c["license"]}}],
             "purl": f"pkg:generic/{c['name']}@{c['version']}"}
            for c in r["components"]
        ],
    }


def build(name: str) -> dict:
    """Artifact bytes plus the two attestations the build system would publish."""
    r = releases.RELEASES[name]
    data = sign.canonical({"name": name, "version": r["version"], "components": r["components"]})
    digest = sign.sha256(data)
    provenance = sign.attest(KEY, name, digest, SLSA, {
        "builder": {"id": r["builder"]}, "branch": r["branch"], "protected": r["protected"]})
    bom = sign.attest(KEY, name, digest, CYCLONEDX, sbom(name)) if r["sbom"] else None
    if r["tampered"]:
        data += b"\ninjected"
    return {"data": data, "provenance": provenance, "sbom": bom}


def _newer(fixed: str, have: str) -> bool:
    return tuple(map(int, fixed.split("."))) > tuple(map(int, have.split(".")))


def matches(name: str) -> list[tuple[str, dict, dict]]:
    """(advisory id, advisory, component) for every affected version in the bill of materials."""
    out = []
    for c in releases.RELEASES[name]["components"]:
        for aid, a in releases.ADVISORIES.items():
            if a["component"] == c["name"] and (
                    a["fixed_in"] is None or _newer(a["fixed_in"], c["version"])):
                out.append((aid, a, c))
    return out


class Board:
    """One visitor's accepted exploitability statements, exceptions, clock and log."""

    def __init__(self) -> None:
        self.days = 0
        self.vex: dict[tuple[str, str], dict] = {}
        self.exceptions: dict[tuple[str, str], dict] = {}
        self.log: list[str] = []

    @property
    def today(self) -> dt.date:
        return TODAY + dt.timedelta(days=self.days)

    def note(self, line: str) -> None:
        self.log.append(f"{self.today.isoformat()} {line}")
        del self.log[:-40]

    def vex_for(self, name: str, finding: str) -> dict | None:
        return self.vex.get((name, finding)) or releases.RELEASES[name]["vex"].get(finding)

    def accept_vex(self, name: str, finding: str, status: str, justification: str,
                   statement: str, role: str) -> None:
        self._known(name, finding)
        if role not in APPROVERS:
            raise Refused("Only application security can publish an exploitability statement.")
        if status not in STATUSES:
            raise Refused("Unknown status.")
        if status == "not_affected" and justification not in JUSTIFICATIONS:
            raise Refused("'not affected' needs one of the standard justifications.")
        if len(statement.strip()) < 15:
            raise Refused("Say why, in a sentence.")
        self.vex[(name, finding)] = {"status": status, "justification": justification,
                                     "statement": statement.strip()[:400], "author": role}
        self.note(f"VEX {finding} on {name}: {status} (by {role})")

    def request_exception(self, name: str, finding: str, control: str, days: int,
                          requester: str) -> None:
        advisory = self._known(name, finding)
        limit = MAX_EXCEPTION_DAYS[advisory["severity"]]
        if len(control.strip()) < 15:
            raise Refused("Name the compensating control.")
        if not 1 <= days <= limit:
            raise Refused(f"A {advisory['severity']} exception lasts at most {limit} days.")
        self.exceptions[(name, finding)] = {
            "control": control.strip()[:400], "days": days, "requester": requester,
            "approved_by": None, "expires": None}
        self.note(f"exception requested for {finding} on {name}, {days} days (by {requester})")

    def approve_exception(self, name: str, finding: str, role: str) -> None:
        ex = self.exceptions.get((name, finding))
        if not ex:
            raise Refused("No exception has been requested for this finding.")
        if role == ex["requester"]:
            raise Refused("The person who asked for an exception cannot approve it.")
        if role not in APPROVERS:
            raise Refused("Only application security can accept this risk.")
        ex["approved_by"] = role
        ex["expires"] = (self.today + dt.timedelta(days=ex["days"])).isoformat()
        self.note(f"exception for {finding} on {name} approved until {ex['expires']} (by {role})")

    @staticmethod
    def _known(name: str, finding: str) -> dict:
        if name not in releases.RELEASES:
            raise Refused("Unknown release.")
        for aid, advisory, _ in matches(name):
            if aid == finding:
                return advisory
        raise Refused("That finding is not in this release.")

    def evaluate(self, name: str) -> dict:
        r = releases.RELEASES[name]
        built = build(name)
        digest = sign.sha256(built["data"])
        checks: list[dict] = []

        def check(cid, title, ok, detail, fix, ssdf):
            checks.append({"id": cid, "title": title, "ok": ok, "detail": detail,
                           "fix": "" if ok else fix, "ssdf": ssdf})

        prov = sign.open_envelope(KEY.public_key(), built["provenance"])
        signed = prov["subject"][0]["digest"]["sha256"] if prov else ""
        check("signature", "Artifact matches its signature", signed == digest,
              f"signed {signed[:12]}, received {digest[:12]}",
              "Rebuild from source and sign again. Find out who changed the file.", "PS.2")
        pred = prov["predicate"] if prov else {}
        builder = pred.get("builder", {}).get("id", "")
        check("builder", "Built on the hardened release runners",
              builder == releases.TRUSTED_BUILDER, builder,
              "Build it in the release pipeline, not on a laptop.", "PO.5")
        check("branch", "Source came from a protected branch", bool(pred.get("protected")),
              f"branch {pred.get('branch')}",
              "Merge to main through review, then release from main.", "PS.1")
        bom = built["sbom"] and sign.open_envelope(KEY.public_key(), built["sbom"])
        check("sbom", "Signed bill of materials for this artifact",
              bool(bom) and bom["subject"][0]["digest"]["sha256"] == digest,
              f"CycloneDX, {len(bom['predicate']['components'])} components" if bom else "missing",
              "Publish a bill of materials from the same build that made the artifact.", "PS.3")
        foreign = [c for c in r["components"] if c["source"] != releases.APPROVED_REGISTRY]
        check("source", "Every dependency came from the approved registry", not foreign,
              ", ".join(f"{c['name']} from {c['source']}" for c in foreign) or "all approved",
              "Mirror the package into the internal registry and pin it by digest.", "PW.4")
        copyleft = [c for c in r["components"] if r["distributed"] and c["license"] in COPYLEFT]
        check("license", "Licenses are allowed in shipped software", not copyleft,
              ", ".join(f"{c['name']} is {c['license']}" + (f" (via {c['via']})" if c["via"]
                        else "") for c in copyleft) or "no copyleft",
              "Replace the component, or get a written legal approval.", "PW.4")

        findings = [self._finding(name, aid, a, c) for aid, a, c in matches(name)]
        findings.sort(key=lambda f: list(SLA_DAYS).index(f["severity"]))
        integrity = [c for c in checks if not c["ok"]]
        open_findings = [f for f in findings if f["blocks"]]
        return {
            "name": name, "version": r["version"], "summary": r["summary"], "team": r["team"],
            "digest": digest, "today": self.today.isoformat(), "checks": checks,
            "findings": findings,
            "decision": "blocked" if integrity or open_findings else "promote",
            "reasons": [c["title"] for c in integrity] + [f["id"] for f in open_findings],
        }

    def _finding(self, name: str, aid: str, a: dict, c: dict) -> dict:
        vex = self.vex_for(name, aid)
        ex = self.exceptions.get((name, aid))
        age = a["age_days"] + self.days
        if vex and vex["status"] == "not_affected":
            state, why = "not affected", vex["justification"].replace("_", " ")
        elif ex and ex["approved_by"] and ex["expires"] >= self.today.isoformat():
            state, why = "excepted", f"until {ex['expires']}: {ex['control']}"
        elif ex and ex["approved_by"]:
            state, why = "open", f"exception expired {ex['expires']}"
        elif ex:
            state, why = "open", "exception requested, waiting for approval"
        else:
            state, why = "open", "no decision yet"
        fix = (f"Upgrade {c['name']} to {a['fixed_in']}." if a["fixed_in"]
               else "No fixed version yet: add a compensating control and ask for an exception.")
        return {
            "id": aid, "title": a["title"], "severity": a["severity"],
            "component": f"{c['name']} {c['version']}", "via": c["via"], "fix": fix,
            "state": state, "why": why, "blocks": state == "open" and a["severity"] in BLOCKING,
            "age_days": age, "sla_days": SLA_DAYS[a["severity"]],
            "past_sla": state == "open" and age > SLA_DAYS[a["severity"]],
            "note": releases.RELEASES[name]["notes"].get(aid, ""),
            "max_exception_days": MAX_EXCEPTION_DAYS[a["severity"]],
            "vex": vex, "exception": ex,
        }

    def metrics(self) -> dict:
        results = [self.evaluate(n) for n in releases.RELEASES]
        findings = [f for r in results for f in r["findings"]]
        coverage = {}
        for c in results[0]["checks"]:
            passed = sum(x["ok"] for r in results for x in r["checks"] if x["id"] == c["id"])
            coverage[c["title"]] = {"passing": passed, "of": len(results), "ssdf": c["ssdf"]}
        return {
            "releases": [{"name": r["name"], "team": r["team"], "decision": r["decision"],
                          "reasons": r["reasons"]} for r in results],
            "promotable": sum(r["decision"] == "promote" for r in results),
            "total": len(results),
            "open_findings": sum(f["state"] == "open" for f in findings),
            "past_sla": sum(f["past_sla"] for f in findings),
            "active_exceptions": sum(f["state"] == "excepted" for f in findings),
            "coverage": coverage,
        }
