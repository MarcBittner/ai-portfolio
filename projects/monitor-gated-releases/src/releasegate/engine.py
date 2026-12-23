"""Promotion through dev, test and production with a monitor bake after each deploy. Metrics are simulated."""

import threading

from .catalog import ENVS, MONITORS, RESTORE_TEST_MAX_DAYS, SERVICES, breaches, threshold

BAKE_MINUTES = 10
TRAFFIC = {"dev": 1, "test": 8, "quiet": 12, "peak": 100}


class Refused(Exception):
    pass


def sample(service: str, key: str, minute: int, load: int, faulty: bool) -> float:
    limit = threshold(service, key)
    if key == "hosts":
        return limit + 1
    wobble = 1 + ((minute * 7) % 5 - 2) * 0.03
    value = limit * (0.3 if key == "errors" else 0.5) * wobble
    # A connection pool that is too small only queues once traffic is high, and builds up over minutes.
    if faulty and load >= 50:
        value *= 1 + max(0, minute - 1) * (1.0 if key == "errors" else 0.3)
    return round(value, 2 if key == "errors" else 0)


class Board:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.services = {}
            self.incidents = []
            for name, spec in SERVICES.items():
                state = {
                    "versions": {"dev": spec["candidate"], "test": spec["live"], "prod": spec["live"]},
                    "candidate": spec["candidate"],
                    "results": {},
                    "faults": {spec["fault"]} if "fault" in spec else set(),
                    "restore_days": spec.get("restore_days", 9 if "SQL" in spec["runs_on"] else None),
                }
                self.services[name] = state
                self._bake(name, "dev", TRAFFIC["dev"])
                if spec.get("tested"):
                    state["versions"]["test"] = spec["candidate"]
                    self._bake(name, "test", TRAFFIC["test"])

    def _bake(self, name: str, env: str, load: int) -> dict:
        state = self.services[name]
        series = {key: [] for key, _, _ in MONITORS}
        no_data = env == "test" and "agent" in state["faults"]
        failed = None
        for minute in range(1, BAKE_MINUTES + 1):
            if no_data:
                failed = {"minute": 5, "monitor": "all", "state": "No Data"}
                break
            for key, label, unit in MONITORS:
                value = sample(name, key, minute, load, "pool" in state["faults"])
                series[key].append(value)
                if failed is None and breaches(key, value, threshold(name, key)):
                    failed = {
                        "minute": minute,
                        "monitor": label,
                        "state": "Alert",
                        "value": value,
                        "limit": threshold(name, key),
                        "unit": unit,
                    }
            if failed:
                break
        result = {"ok": failed is None, "failed": failed, "series": series, "load": load, "version": state["candidate"]}
        state["results"][env] = result
        return result

    def promote(self, name: str, env: str, approver: str = "", traffic: str = "peak") -> dict:
        with self.lock:
            state = self._get(name)
            if env not in ("test", "prod"):
                raise Refused("Only test and production are promoted by hand; dev deploys on merge.")
            previous = ENVS[ENVS.index(env) - 1]
            before = state["results"].get(previous)
            if not before or not before["ok"] or before["version"] != state["candidate"]:
                raise Refused(f"{state['candidate']} has not passed {previous} yet.")
            if env == "prod":
                if state["versions"]["prod"] == state["candidate"]:
                    raise Refused(f"{state['candidate']} is already in production.")
                if not approver.strip():
                    raise Refused("Production needs a named approver.")
                days = state["restore_days"]
                if days is not None and days > RESTORE_TEST_MAX_DAYS:
                    raise Refused(
                        f"The database restore was last tested {days} days ago; the limit is {RESTORE_TEST_MAX_DAYS}."
                    )
                if traffic not in ("peak", "quiet"):
                    raise Refused("Traffic is peak or quiet.")
            last_good = state["versions"][env]
            state["versions"][env] = state["candidate"]
            result = self._bake(name, env, TRAFFIC[traffic if env == "prod" else "test"])
            result["approver"] = approver.strip()[:60] if env == "prod" else ""
            if not result["ok"]:
                state["versions"][env] = last_good
                self.incidents.insert(
                    0,
                    {
                        "service": name,
                        "env": env,
                        "version": state["candidate"],
                        "restored": last_good,
                        "approver": result["approver"],
                        **result["failed"],
                    },
                )
                del self.incidents[20:]
            return result

    def fix(self, name: str) -> str:
        with self.lock:
            state = self._get(name)
            if "pool" in state["faults"]:
                state["faults"].discard("pool")
                state["candidate"] = SERVICES[name]["fixed"]
                state["versions"]["dev"] = state["candidate"]
                state["results"] = {}
                self._bake(name, "dev", TRAFFIC["dev"])
                return f"{state['candidate']} built with a larger connection pool and passed dev."
            if "agent" in state["faults"]:
                state["faults"].discard("agent")
                state["results"].pop("test", None)
                return "Datadog agent reinstalled on the test hosts. Promote to test again."
            if state["restore_days"] is not None and state["restore_days"] > RESTORE_TEST_MAX_DAYS:
                state["restore_days"] = 0
                return "Restore test recorded today."
            raise Refused("Nothing to fix on this service.")

    def _get(self, name: str) -> dict:
        if name not in self.services:
            raise Refused(f"Unknown service: {name}")
        return self.services[name]

    def snapshot(self) -> dict:
        with self.lock:
            rows = []
            for name, state in self.services.items():
                spec = SERVICES[name]
                days = state["restore_days"]
                fix = None
                if "pool" in state["faults"] and any(i["service"] == name for i in self.incidents):
                    fix = f"Build {spec['fixed']} with the fix"
                elif "agent" in state["faults"] and "test" in state["results"]:
                    fix = "Reinstall Datadog agent"
                elif days is not None and days > RESTORE_TEST_MAX_DAYS:
                    fix = "Record restore test"
                rows.append(
                    {
                        "name": name,
                        "what": spec["what"],
                        "runs_on": spec["runs_on"],
                        "versions": dict(state["versions"]),
                        "candidate": state["candidate"],
                        "results": dict(state["results"]),
                        "restore_days": days,
                        "fix": fix,
                        "limits": {key: threshold(name, key) for key, _, _ in MONITORS},
                    }
                )
            return {
                "services": rows,
                "incidents": list(self.incidents),
                "monitors": [{"key": k, "label": label, "unit": u} for k, label, u in MONITORS],
            }
