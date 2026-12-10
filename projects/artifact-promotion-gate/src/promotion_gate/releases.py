"""Four synthetic release candidates. Package names and advisory ids are invented."""

from __future__ import annotations

TRUSTED_BUILDER = "ci://hardened-runners/release"
APPROVED_REGISTRY = "registry.internal"


def _c(name, version, license_="Apache-2.0", source=APPROVED_REGISTRY, via=""):
    return {"name": name, "version": version, "license": license_, "source": source, "via": via}


ADVISORIES = {
    "SYN-2026-0101": {
        "component": "fastxml", "severity": "critical", "fixed_in": "3.2.0", "age_days": 4,
        "title": "Entity expansion in the XML parser allows remote code execution",
    },
    "SYN-2026-0102": {
        "component": "netframe", "severity": "high", "fixed_in": None, "age_days": 12,
        "title": "A crafted frame header crashes the listener",
    },
    "SYN-2026-0103": {
        "component": "yamlkit", "severity": "high", "fixed_in": "6.1.0", "age_days": 20,
        "title": "Unsafe loader builds arbitrary objects",
    },
    "SYN-2026-0104": {
        "component": "logfmt", "severity": "medium", "fixed_in": "1.9.2", "age_days": 30,
        "title": "Log lines are not escaped",
    },
}

RELEASES = {
    "telemetry-relay": {
        "version": "2.8.1",
        "summary": "Service that relays vehicle telemetry to the ground. Shipped to customers.",
        "team": "Comms", "builder": TRUSTED_BUILDER, "branch": "main", "protected": True,
        "distributed": True, "tampered": False, "sbom": True,
        "components": [
            _c("netframe", "4.0.3", "BSD-3-Clause"),
            _c("configload", "2.2.0", "MIT"),
            _c("fastxml", "3.1.4", "MIT", via="configload"),
            _c("logfmt", "1.9.0", "MIT"),
        ],
        "vex": {},
        "notes": {
            "SYN-2026-0101": "fastxml comes in through configload. The relay reads its config as "
            "TOML, and the XML code path is never called at runtime. I checked with a coverage "
            "run over the full integration suite.",
            "SYN-2026-0102": "We do use netframe for the radio link listener, so a bad frame "
            "can reach it. No fixed version is out yet. The listener restarts in under a second.",
        },
    },
    "route-planner": {
        "version": "4.2.0",
        "summary": "Mission route planning library. Shipped to customers.",
        "team": "Autonomy", "builder": TRUSTED_BUILDER, "branch": "main", "protected": True,
        "distributed": True, "tampered": False, "sbom": True,
        "components": [
            _c("geomath", "7.4.1", "BSD-3-Clause"),
            _c("yamlkit", "6.0.1", "MIT"),
            _c("logfmt", "1.9.2", "MIT"),
        ],
        "vex": {
            "SYN-2026-0103": {
                "status": "not_affected",
                "justification": "vulnerable_code_not_in_execute_path",
                "statement": "Only the safe loader is imported. A lint rule bans the other one.",
                "author": "appsec",
            }
        },
        "notes": {},
    },
    "ground-console": {
        "version": "1.9.0",
        "summary": "Operator console installed at customer sites.",
        "team": "Ground", "builder": "laptop://developer", "branch": "hotfix-demo",
        "protected": False, "distributed": True, "tampered": False, "sbom": True,
        "components": [
            _c("uikit", "12.0.0", "MIT"),
            _c("chartdraw", "2.1.0", "AGPL-3.0", via="uikit"),
            _c("mapcache", "0.4.0", "MIT", source="github-tarball"),
            _c("logfmt", "1.9.0", "MIT"),
        ],
        "vex": {},
        "notes": {},
    },
    "sensor-fusion": {
        "version": "5.0.2",
        "summary": "Sensor fusion image. Its bytes were changed after signing.",
        "team": "Perception", "builder": TRUSTED_BUILDER, "branch": "main", "protected": True,
        "distributed": True, "tampered": True, "sbom": True,
        "components": [_c("geomath", "7.4.1", "BSD-3-Clause"), _c("logfmt", "1.9.2", "MIT")],
        "vex": {},
        "notes": {},
    },
}
