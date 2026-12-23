"""Build, test, scan, sign, publish, promote and retire. State is in memory and shared by visitors."""

import threading

from . import attest, checks
from .build import build, parse
from .catalog import ADVISORIES, ARCHIVE, DEFINITIONS, FIXES

KEEP = 8


class Refused(Exception):
    pass


class Portfolio:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.versions = {name: entry["version"] for name, entry in ARCHIVE.items()}
            self.images = {name: {"definition": text, "stable": None, "candidate": None, "retired": [], "last": None}
                           for name, text in DEFINITIONS.items()}
            self.advisories = [a for a in ADVISORIES if a["fixed"] is None]  # fixes not yet announced
            for name in self.images:
                run = self.run(name)
                if run["passed"]:
                    self.promote(name)
            self.versions.update(FIXES)
            self.advisories = ADVISORIES

    def run(self, name: str, definition_text: str | None = None) -> dict:
        with self.lock:
            record = self.images[name]
            text = definition_text if definition_text is not None else record["definition"]
            definition = parse(text, expected_name=name)
            image = build(definition, self.versions)
            report = checks.inspect(image, definition, self.advisories)
            failed = [c for c in report["checks"] if not c["ok"]]
            blocking = [f for f in report["findings"] if f["blocks"]]
            passed = not failed and not blocking
            stages = [
                {"name": "build", "ok": True, "detail": f"{len(image['platforms'])} platforms, {image['size_mb']} MB"},
                {"name": "test", "ok": not failed,
                 "detail": f"{len(report['checks']) - len(failed)} of {len(report['checks'])} checks pass"},
                {"name": "scan", "ok": not blocking, "detail": f"{len(blocking)} fixable critical or high"},
            ]
            result = {"image": image, "report": report, "passed": passed, "stages": stages, "definition": text,
                      "signature": None, "provenance": None}
            if passed:
                result["provenance"] = attest.provenance(name, image, text)
                result["signature"] = attest.sign(image["digest"], result["provenance"])
                record["candidate"] = result
            else:
                record["candidate"] = None
            stages.append({"name": "sign", "ok": passed,
                           "detail": "signature and provenance written" if passed else "skipped: a gate failed"})
            stages.append({"name": "publish", "ok": passed,
                           "detail": "published to candidate" if passed else "not published"})
            record["definition"] = text
            record["last"] = result
            return result

    def promote(self, name: str) -> dict:
        """Move the candidate digest to stable without rebuilding it."""
        with self.lock:
            record = self.images[name]
            candidate = record["candidate"]
            if not candidate:
                raise Refused("there is no candidate: the last build did not pass every gate")
            if any(f["blocks"] for f in checks.scan(candidate["image"]["packages"], self.advisories)):
                raise Refused("a new advisory affects the candidate: rebuild it first")
            if not attest.verify(candidate["image"]["digest"], candidate["provenance"], candidate["signature"]):
                raise Refused("the signature does not match the image")
            old = record["stable"]
            if old and old["image"]["digest"] != candidate["image"]["digest"]:
                record["retired"] = ([{"release": old, "retired": False}] + record["retired"])[:KEEP]
            record["stable"], record["candidate"] = candidate, None
            return candidate

    def retire(self, name: str, digest: str) -> None:
        with self.lock:
            for entry in self.images[name]["retired"]:
                if entry["release"]["image"]["digest"] == digest and not entry["retired"]:
                    entry["retired"] = True
                    return
            raise Refused("only a superseded release can be retired")

    def rebuild_affected(self) -> list[str]:
        with self.lock:
            affected = [n for n in self.images if self.state(n) == "rebuild needed" and not self.images[n]["candidate"]]
            for name in affected:
                release = self.images[name]["stable"]
                self.run(name, release["definition"])
            return affected

    def stable_findings(self, name: str) -> list[dict]:
        release = self.images[name]["stable"]
        return checks.scan(release["image"]["packages"], self.advisories) if release else []

    def state(self, name: str) -> str:
        record = self.images[name]
        if record["candidate"] and (
            not record["stable"] or record["candidate"]["image"]["digest"] != record["stable"]["image"]["digest"]
        ):
            return "ready to promote"
        if record["last"] and not record["last"]["passed"]:
            return "blocked"
        if any(f["blocks"] for f in self.stable_findings(name)):
            return "rebuild needed"
        return "up to date"
