"""Simulated vendor consoles. Each keeps its own state and speaks its own dialect."""

from __future__ import annotations


class ConsoleTimeout(Exception):
    pass


class Harrier:
    """Every contain request opens a job. A host is cut off while any job is open, and lift closes one job."""

    def __init__(self) -> None:
        self.jobs: list[dict] = []
        self.lifts: list[dict] = []
        self.fault: str | None = None

    def handle(self, method: str, path: str, body: dict | None) -> tuple[int, dict]:
        fault, self.fault = self.fault, None
        if fault == "before":
            raise ConsoleTimeout
        answer = self._handle(method, path, body or {})
        if fault == "after":
            raise ConsoleTimeout
        return answer

    def _open(self, device: str) -> list[dict]:
        return [j for j in self.jobs if j["device_id"] == device and j["state"] == "open"]

    def _handle(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        if (method, path) == ("POST", "/v2/devices/contain"):
            job = {
                "job": f"cj-{len(self.jobs) + 1}",
                "device_id": body["ids"][0],
                "reference": body["reference"],
                "state": "open",
            }
            self.jobs.append(job)
            return 202, {"job": job["job"]}
        if (method, path) == ("POST", "/v2/devices/lift"):
            for job in self._open(body["ids"][0])[:1]:
                job["state"] = "closed"
            self.lifts.append({"job": f"lj-{len(self.lifts) + 1}", "reference": body["reference"]})
            return 202, {"job": self.lifts[-1]["job"]}
        if path.startswith("/v2/jobs?reference="):
            ref = path.split("=", 1)[1]
            return 200, {"jobs": [j["job"] for j in self.jobs + self.lifts if j["reference"] == ref]}
        device = path.rsplit("/", 1)[1]
        return 200, {"device_id": device, "containment": "contained" if self._open(device) else "normal"}


class Otter:
    """PUT stores the wish at once. The agent applies it at its next check-in, seen here on the second read."""

    def __init__(self) -> None:
        self.desired: dict[str, str] = {}
        self.effective: dict[str, str] = {}
        self.reads: dict[str, int] = {}

    def handle(self, method: str, path: str, body: dict | None) -> tuple[int, dict]:
        agent = path.split("/")[2]
        if method == "PUT":
            self.desired[agent] = body["mode"]
            self.reads[agent] = 0
        else:
            self.reads[agent] = self.reads.get(agent, 0) + 1
            if self.reads[agent] >= 2:
                self.effective[agent] = self.desired.get(agent, "open")
        return 200, {"desired": self.desired.get(agent, "open"), "effective": self.effective.get(agent, "open")}
