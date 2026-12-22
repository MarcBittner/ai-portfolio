"""The release decision: written rules first, then test evidence, then the files that would be deployed."""

import hashlib
import json

from mcp.server.fastmcp import FastMCP

from .bundle import bundle
from .evals import evaluate, worse_than
from .spec import DEPLOYED, MODELS, AgentSpec
from .tools import REGISTRY

REPEATS = 100
MIN_RATE_LOW = 0.90


def _check(name: str, ok: bool, detail: str, fix: str = "") -> dict:
    return {"name": name, "ok": ok, "detail": detail, "fix": "" if ok else fix}


def rule_checks(spec: AgentSpec) -> list[dict]:
    unknown = [t for t in spec.tools if t not in REGISTRY]
    known = [t for t in spec.tools if t in REGISTRY]
    writes = [t for t in known if REGISTRY[t].access == "write"]
    ungated = [t for t in writes if t not in spec.approval_required]
    restricted = [t for t in known if REGISTRY[t].data == "restricted"]
    public = MODELS[spec.model].route != "in-account"
    return [
        _check(
            "Every tool is in the registry",
            not unknown,
            "Not registered: " + ", ".join(unknown) if unknown else f"Registered tools: {len(known)}",
            "Register the tool with an owner before an agent can use it.",
        ),
        _check(
            "Actions that change money or limits wait for a person",
            not ungated,
            "No approval on: " + ", ".join(ungated) if ungated else f"Write tools: {len(writes)}, all held for approval",
            "Tick 'needs approval' for " + ", ".join(ungated) + ".",
        ),
        _check(
            "Restricted customer data stays in the bank's account",
            not (public and restricted),
            f"Public model API would see data from: {', '.join(restricted)}"
            if public and restricted
            else f"Model route: {MODELS[spec.model].route}",
            "Choose a model on a private endpoint.",
        ),
    ]


def eval_checks(spec: AgentSpec, new: dict, old: dict) -> list[dict]:
    regressed = worse_than(new["passed"], new["runs"], old["passed"], old["runs"])
    return [
        _check(
            "Test pass rate is high enough, allowing for chance",
            new["rate_low"] >= MIN_RATE_LOW,
            f"{new['passed']}/{new['runs']} passed; the low end of the 95% range is {new['rate_low']:.1%}, "
            f"the floor is {MIN_RATE_LOW:.0%}",
            "Use a more reliable model or tighten the agent, then run again.",
        ),
        _check(
            "Not worse than the version in production",
            not regressed,
            f"{new['rate']:.1%} against {old['rate']:.1%} today",
            "The drop is larger than chance explains. Do not ship this change as it is.",
        ),
        _check(
            "Cost and latency are inside the budget",
            new["p95_usd"] <= spec.max_usd_per_run and new["p95_seconds"] <= spec.max_seconds_per_run,
            f"95th percentile ${new['p95_usd']:.4f} and {new['p95_seconds']}s per run; "
            f"budget ${spec.max_usd_per_run} and {spec.max_seconds_per_run}s",
            "Raise the budget with its owner, or make the agent cheaper.",
        ),
    ]


class AuditLog:
    """Append-only, each entry carrying the hash of the one before."""

    def __init__(self) -> None:
        self.entries: list[dict] = []

    def add(self, record: dict) -> dict:
        previous = self.entries[-1]["hash"] if self.entries else "0" * 64
        entry = {"n": len(self.entries) + 1, "previous": previous, **record}
        entry["hash"] = _digest(entry)
        self.entries.append(entry)
        return entry

    def verify(self) -> bool:
        previous = "0" * 64
        for entry in self.entries:
            body = {k: v for k, v in entry.items() if k != "hash"}
            if entry["previous"] != previous or _digest(body) != entry["hash"]:
                return False
            previous = entry["hash"]
        return True


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


async def release(spec: AgentSpec, server: FastMCP, audit: AuditLog, seed: int = 7) -> dict:
    rules = rule_checks(spec)
    deployed = DEPLOYED[spec.agent]
    new = await evaluate(spec, server, REPEATS, seed)
    old = await evaluate(deployed, server, REPEATS, seed + 1)
    checks = rules + eval_checks(spec, new, old)
    passed = all(c["ok"] for c in checks)
    files = bundle(spec) if passed else {}
    entry = audit.add(
        {
            "agent": spec.name,
            "version": spec.version,
            "decision": "released" if passed else "blocked",
            "spec_sha256": _digest(spec.model_dump()),
            "failed": [c["name"] for c in checks if not c["ok"]],
            "pass_rate": new["rate"],
        }
    )
    return {
        "decision": entry["decision"],
        "checks": checks,
        "evals": new,
        "deployed": {"version": deployed.version, **old},
        "files": files,
        "audit": entry,
    }
