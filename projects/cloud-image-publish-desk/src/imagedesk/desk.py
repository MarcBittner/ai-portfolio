"""A simulated image delivery system: one image build, nine regional mirrors, and a clock that only moves on actions."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from . import repo, slo
from .checks import CHECKS, run_suite

FLEET = json.loads(Path(__file__).with_name("fleet.json").read_text())
START = datetime(2026, 12, 21, 6, 0, tzinfo=UTC)
SAMPLE = 5
BAD_TARGET = "azure/westeurope/arm64"
PACKAGES = b"Package: cloud-init\nVersion: 24.4\n"
# 30 days of earlier publications and mirror samples that the current build and incident add to.
PUBLISH_HISTORY = (2, 540)
MIRROR_HISTORY = (58, 9 * slo.PERIOD_MINUTES // SAMPLE)


class Refused(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.now = START
        self.mirrors = {f"{m['cloud']}/{m['region']}": {"fault": None, "since": None, "redirect": None}
                        for m in FLEET["mirrors"]}
        self.targets = [f"{m}/{arch}" for m in self.mirrors for arch in FLEET["arches"]]
        self.state = dict.fromkeys(self.targets, "built")
        self.results: dict[str, dict[str, str | None]] = {}
        self.fixed = False
        self.history: list[dict[str, bool]] = [dict.fromkeys(self.mirrors, False) for _ in range(72)]
        self.incident: dict | None = None
        self.events: list[dict] = []
        self.log(f"Image build {FLEET['release']} / {FLEET['serial']} ready for test in {len(self.targets)} targets")

    def log(self, text: str) -> None:
        self.events.append({"at": self.now.strftime("%H:%M"), "text": text})

    def tick(self, minutes: int) -> None:
        for _ in range(minutes // SAMPLE):
            self.now += timedelta(minutes=SAMPLE)
            self.history.append({name: self.mirror_report(name)["ok"] is False for name in self.mirrors})

    def _published_at(self, name: str) -> datetime:
        fault = self.mirrors[name]["fault"]
        if fault == "stale":
            return self.mirrors[name]["since"]
        return self.now - timedelta(minutes=12)

    def mirror_report(self, name: str) -> dict:
        index = PACKAGES[:-9] if self.mirrors[name]["fault"] == "corrupt" else PACKAGES
        release = repo.build_release(self._published_at(name), PACKAGES)
        return repo.check_mirror(release, index, repo.INDEX, self.now, FLEET["mirror_max_lag_minutes"])

    def boot_seconds(self, target: str) -> float:
        return 41 + sum(map(ord, target)) % 23

    def cloud_init_status(self, target: str) -> str:
        return "degraded: datasource timed out" if target == BAD_TARGET and not self.fixed else "done"

    def kernel_flavour(self, target: str) -> str:
        return target.split("/")[0]

    def mirror_problems(self, target: str) -> list[str]:
        name = target.rsplit("/", 1)[0]
        serving = self.mirrors[name]["redirect"] or name
        return self.mirror_report(serving)["problems"]

    def run_tests(self) -> None:
        pending = [t for t in self.targets if self.state[t] != "published"]
        if not pending:
            raise Refused("Every target is already published.")
        self.tick(25)
        self.results.update(run_suite(self, pending))
        for t in pending:
            self.state[t] = "failed" if any(self.results[t].values()) else "passed"
        failed = [t for t in pending if self.state[t] == "failed"]
        self.log(f"Test run: {len(pending) - len(failed)} passed, {len(failed)} failed"
                 + (f" ({', '.join(failed[:3])}{'…' if len(failed) > 3 else ''})" if failed else ""))

    def promote(self, hold_failed: bool) -> None:
        untested = [t for t in self.targets if self.state[t] == "built"]
        if untested:
            raise Refused("Run tests first: nothing is published untested.")
        failed = [t for t in self.targets if self.state[t] in ("failed", "held")]
        if failed and not hold_failed:
            raise Refused(f"Promotion blocked: {len(failed)} target(s) failed, first {failed[0]}.")
        ready = [t for t in self.targets if self.state[t] == "passed"]
        if not ready:
            raise Refused("Nothing new has passed since the last promotion.")
        self.tick(10)
        for t in self.targets:
            if t in ready:
                self.state[t] = "published"
            elif t in failed:
                self.state[t] = "held"
        self.log(f"Published {len(ready)} target(s)" + (f", held {len(failed)}" if failed else ""))

    def fix_image(self) -> None:
        if self.fixed:
            raise Refused("The fix is already in this build.")
        self.fixed = True
        self.tick(20)
        if self.state[BAD_TARGET] != "published":
            self.state[BAD_TARGET] = "built"
            self.results.pop(BAD_TARGET, None)
        self.log(f"Rebuilt {BAD_TARGET} with the datasource timeout fix; it needs testing again")

    def break_mirror(self, name: str, fault: str) -> None:
        if name not in self.mirrors or fault not in ("stale", "corrupt"):
            raise Refused("Unknown mirror or fault.")
        if self.incident and not self.incident["closed"]:
            raise Refused("Finish the open incident first.")
        # A stale mirror stopped syncing two hours ago and nothing has looked since.
        self.mirrors[name].update(fault=fault, since=self.now - timedelta(minutes=120))
        self.incident = {"mirror": name, "fault": fault, "done": [], "started": self.now, "closed": False,
                         "first_event": len(self.events)}
        what = "stopped syncing" if fault == "stale" else "served a half-written package index"
        self.log(f"Fault injected: {name} mirror {what}")
        self.tick(60)

    def runbook(self, step: str) -> None:
        inc = self.incident
        if not inc or inc["closed"]:
            raise Refused("There is no open incident.")
        expected = slo.RUNBOOK[len(inc["done"])]
        if step != expected["id"]:
            raise Refused(f"Next step is '{expected['label']}'.")
        name = inc["mirror"]
        mirror = self.mirrors[name]
        if step == "confirm":
            self.log(f"Confirmed on {name}: " + "; ".join(self.mirror_report(name)["problems"]))
            self.tick(5)
        elif step == "redirect":
            other = self.neighbour(name)
            mirror["redirect"] = other
            self.log(f"Clients of {name} now use {other}")
            self.tick(5)
        elif step == "resync":
            mirror.update(fault=None, since=None)
            self.tick(30)
            self.log(f"Resynced {name}")
        else:
            report = self.mirror_report(name)
            mirror["redirect"] = None
            self.log(f"Verified {name}: {report['lag_minutes']:.0f} min old, hashes match. Traffic returned")
            inc["closed"] = True
            inc["ended"] = self.now
        inc["done"].append(step)

    def neighbour(self, name: str) -> str:
        cloud = name.split("/")[0]
        healthy = [m for m in self.mirrors if m != name and not self.mirrors[m]["fault"]]
        return next((m for m in healthy if m.startswith(cloud + "/")), healthy[0])

    def _ratio(self, minutes: int) -> float:
        samples = self.history[-max(1, minutes // SAMPLE):]
        return sum(sum(s.values()) for s in samples) / (len(samples) * len(self.mirrors))

    def slos(self) -> list[dict]:
        bad_samples = sum(sum(s.values()) for s in self.history)
        held = sum(s == "held" for s in self.state.values())
        published = sum(s == "published" for s in self.state.values())
        rows = []
        mirror_ratios = {m: self._ratio(m) for w in slo.WINDOWS for m in (w.long, w.short)}
        publish_ratio = held / len(self.targets)
        publish_ratios = dict.fromkeys(mirror_ratios, publish_ratio)
        counts = {
            slo.MIRROR: (MIRROR_HISTORY[0] + bad_samples, MIRROR_HISTORY[1], mirror_ratios),
            slo.PUBLISH: (PUBLISH_HISTORY[0] + held, PUBLISH_HISTORY[1] + published + held, publish_ratios),
        }
        for objective, (bad, total, ratios) in counts.items():
            window = slo.firing(ratios, objective.objective)
            rows.append({
                "name": objective.name,
                "title": objective.title,
                "objective": objective.objective,
                "attainment": 1 - bad / total,
                "budget_left": slo.budget_left(bad, total, objective.objective),
                "burn_1h": ratios[60] / (1 - objective.objective),
                "alert": window.severity if window else None,
            })
        return rows

    def postmortem(self) -> str:
        inc = self.incident
        if not inc or not inc["closed"]:
            raise Refused("Close the incident with all four runbook steps first.")
        bad = sum(sum(s.values()) for s in self.history)
        budget = bad / (MIRROR_HISTORY[1] * (1 - slo.MIRROR.objective))
        cause = "sync job stopped and no freshness check paged" if inc["fault"] == "stale" else (
            "index file replaced before it was fully written")
        action = "Alert on sync job age, not only on Release file age." if inc["fault"] == "stale" else (
            "Publish indexes by hash and swap the Release file last.")
        lines = [f"# Post-mortem: {inc['mirror']} mirror, {START:%Y-%m-%d}", "",
                 f"Impact: {bad * SAMPLE} mirror-minutes unhealthy, {budget:.1%} of the 30-day error budget.",
                 f"Cause: {cause}.", "", "## Timeline (UTC)"]
        lines += [f"- {e['at']} {e['text']}" for e in self.events[inc["first_event"]:]]
        lines += ["", "## Actions", f"- [ ] {action}", "- [ ] Automate steps 2 and 3 of the runbook."]
        return "\n".join(lines) + "\n"

    def metrics(self) -> str:
        lines = ["# TYPE imagedesk_mirror_lag_minutes gauge"]
        for name in self.mirrors:
            cloud, region = name.split("/")
            lag = self.mirror_report(name)["lag_minutes"]
            lines.append(f'imagedesk_mirror_lag_minutes{{cloud="{cloud}",region="{region}"}} {lag}')
        lines.append("# TYPE imagedesk_image_state gauge")
        for target, state in self.state.items():
            cloud, region, arch = target.split("/")
            lines.append(f'imagedesk_image_state{{cloud="{cloud}",region="{region}",arch="{arch}",'
                         f'state="{state}"}} 1')
        return "\n".join(lines) + "\n"

    def snapshot(self) -> dict:
        inc = self.incident
        mirrors = []
        for name, mirror in self.mirrors.items():
            mirrors.append({"name": name, **self.mirror_report(name), "redirect": mirror["redirect"]})
        return {
            "release": FLEET["release"],
            "serial": FLEET["serial"],
            "clock": self.now.strftime("%H:%M UTC"),
            "checks": list(CHECKS),
            "targets": [{"name": t, "state": self.state[t], "results": self.results.get(t)} for t in self.targets],
            "mirrors": mirrors,
            "slos": self.slos(),
            "incident": inc and {
                "mirror": inc["mirror"], "closed": inc["closed"],
                "steps": [{**s, "done": s["id"] in inc["done"]} for s in slo.RUNBOOK],
            },
            "events": self.events[::-1],
        }
