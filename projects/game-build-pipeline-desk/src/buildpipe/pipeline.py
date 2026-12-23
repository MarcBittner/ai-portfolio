"""Build records, failure triage and the pipeline run itself."""

import hashlib
import random
import re
from dataclasses import dataclass, field

from .catalog import CAUSES, PLATFORM_FACTOR, SITES, STAGES, TITLES

HISTORY_MIX = {"sdk": 11, "disk": 7, "shader": 6, "asset": 4, "p4": 3, "sign": 2}


@dataclass
class Build:
    id: int
    changelist: int
    title: str
    platform: str
    day: int
    stages: list[dict] = field(default_factory=list)
    status: str = "passed"
    log: str = ""
    artifact: dict | None = None
    sent_to: list[str] = field(default_factory=list)

    @property
    def minutes(self) -> int:
        return sum(s["minutes"] for s in self.stages)


def age(days: int) -> str:
    return "today" if days == 0 else f"{days} day{'s' if days > 1 else ''} ago"


def classify(log: str) -> str | None:
    return next((key for key, c in CAUSES.items() if re.search(c["pattern"], log)), None)


def stage_minutes(stage: str, platform: str) -> int:
    base = dict(STAGES)[stage]
    return base if stage == "Validate" else round(base * PLATFORM_FACTOR[platform])


def run_build(build: Build, fault: str | None, guards: set[str]) -> Build:
    """A guarded cause is caught in Validate; otherwise it fails at its usual stage."""
    applies = fault is not None and build.platform in CAUSES[fault]["platforms"]
    fail_at = None
    if applies:
        fail_at = "Validate" if fault in guards else CAUSES[fault]["stage"]
    for name, _ in STAGES:
        state = "failed" if name == fail_at else "passed"
        build.stages.append({"name": name, "minutes": stage_minutes(name, build.platform), "state": state})
        if state == "failed":
            build.status = "failed"
            build.log = CAUSES[fault]["log"].format(platform=build.platform)
            break
    if build.status == "passed":
        key = f"{build.title}/{build.platform}/{build.changelist}"
        build.artifact = {
            "path": f"artifacts/{build.title.lower().replace(' ', '-')}/{build.platform.lower()}/CL{build.changelist}.zip",
            "gb": round(6 + 19 * PLATFORM_FACTOR[build.platform] * (1 + len(build.title) % 3 / 4), 1),
            "sha256": hashlib.sha256(key.encode()).hexdigest(),
        }
    return build


class Pipeline:
    def __init__(self):
        self.builds: list[Build] = []
        self.guards: set[str] = set()
        self.changelist = 48200
        self._seed()

    def _seed(self):
        rng = random.Random(7)
        targets = [(t, p) for t, platforms in TITLES.items() for p in platforms]
        faults = [key for key, n in HISTORY_MIX.items() for _ in range(n)]
        slots = [(day, t, p) for day in range(14, 0, -1) for t, p in targets]
        chosen: dict[int, str] = {}
        for key in faults:
            free = [i for i, (_, _, p) in enumerate(slots) if i not in chosen and p in CAUSES[key]["platforms"]]
            chosen[rng.choice(free)] = key
        for i, (day, title, platform) in enumerate(slots):
            self.changelist += rng.randint(1, 9)
            build = Build(i + 1, self.changelist, title, platform, day)
            self.builds.append(run_build(build, chosen.get(i), set()))

    def submit(self, title: str, platforms: list[str], fault: str | None) -> list[Build]:
        unknown = [p for p in platforms if p not in TITLES[title]]
        if not platforms or unknown:
            raise ValueError(f"{title} ships on {', '.join(TITLES[title])}")
        if fault and not set(CAUSES[fault]["platforms"]) & set(platforms):
            raise ValueError(f"'{CAUSES[fault]['name']}' only happens on {', '.join(CAUSES[fault]['platforms'])}")
        self.changelist += 1
        made = []
        for platform in dict.fromkeys(platforms):
            build = Build(len(self.builds) + 1, self.changelist, title, platform, 0)
            self.builds.append(run_build(build, fault, self.guards))
            made.append(build)
        return made

    def distribute(self, build_id: int, site: str) -> Build:
        build = next((b for b in self.builds if b.id == build_id), None)
        if build is None or site not in SITES:
            raise KeyError(build_id)
        if build.artifact is None:
            raise ValueError("A failed build has no artifact to send.")
        if site not in build.sent_to:
            build.sent_to.append(site)
        return build

    def failures(self) -> list[dict]:
        groups: dict[str, list[Build]] = {}
        for b in self.builds:
            if b.status == "failed":
                groups.setdefault(classify(b.log) or "other", []).append(b)
        rows = []
        for key, builds in groups.items():
            cause = CAUSES[key]
            rows.append({
                "key": key, "name": cause["name"], "count": len(builds), "owner": cause["owner"], "fix": cause["fix"],
                "hours_lost": round(sum(b.minutes for b in builds) / 60, 1),
                "platforms": sorted({b.platform for b in builds}), "log": builds[-1].log,
                "guarded": key in self.guards,
            })
        return sorted(rows, key=lambda r: -r["hours_lost"])

    def health(self) -> list[dict]:
        rows = []
        for platform in PLATFORM_FACTOR:
            mine = [b for b in self.builds if b.platform == platform]
            good = [b for b in mine if b.status == "passed"]
            rows.append({
                "platform": platform, "builds": len(mine),
                "success": round(100 * len(good) / len(mine)),
                "minutes": round(sum(b.minutes for b in good) / len(good)) if good else 0,
            })
        return rows

    def postmortem(self, key: str) -> str:
        hit = [b for b in self.builds if b.status == "failed" and classify(b.log) == key]
        if not hit:
            raise KeyError(key)
        cause = CAUSES[key]
        hours = round(sum(b.minutes for b in hit) / 60, 1)
        when = [f"- CL {b.changelist}, {b.title}, {b.platform}: stopped at {b.stages[-1]['name']} "
                f"after {b.minutes} min ({age(b.day)})" for b in hit[-6:]]
        status = "In the pipeline now." if key in self.guards else "Not yet added."
        return "\n".join([
            f"# Postmortem draft: {cause['name']}", "",
            "## Impact",
            (f"{len(hit)} failed builds and {hours} agent hours lost across "
             f"{', '.join(sorted({b.platform for b in hit}))}."), "",
            "## Latest occurrences", *when, "",
            "## Evidence", f"`{hit[-1].log}`", "",
            "## Action", f"{cause['fix']} Owner: {cause['owner']}.",
            f"Check before the full build: `{cause['guard']}`. {status}", "",
            "## Still to fill in", "- Why the change reached the full build", "- Who was on call and when they knew",
        ])

    def jenkinsfile(self) -> str:
        checks = ["p4 sync"] + [CAUSES[k]["guard"] for k in CAUSES if k in self.guards]
        lines = ["pipeline {", "  agent { label \"${PLATFORM}\" }", "  parameters {",
                 "    choice(name: 'PLATFORM', choices: ['Windows', 'PS5', 'Xbox', 'Switch', 'iOS', 'Android'])",
                 "    string(name: 'CHANGELIST')", "  }", "  stages {"]
        for name, _ in STAGES:
            steps = checks if name == "Validate" else [f"python ci/{name.lower().replace(' ', '_')}.py"]
            body = [f"        script {{ isUnix() ? sh('{s}') : bat('{s}') }}" for s in steps]
            lines += [f"    stage('{name}') {{", "      steps {", *body, "      }", "    }"]
        return "\n".join(lines + ["  }", "}"])
