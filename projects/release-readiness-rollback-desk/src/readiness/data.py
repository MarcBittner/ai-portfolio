"""Fictional releases of a fictional claims-triage agent service."""

from __future__ import annotations

SERVICE = "triage-agent"
IMAGE = "registry.example.internal/triage-agent"

GOOD_PLAN = ("Roll back by reverting the image digest commit in the GitOps repo to sha256:7c1e90 and let Argo CD sync. "
             "Trigger: any burn-rate alert on the canary, or support reports wrong triage twice in an hour. "
             "The on-call SRE decides and does not need approval. "
             "No schema migration in this release, so stored data needs no change.")
WEAK_PLAN = ("If something looks wrong we will roll back quickly. "
             "The team has done this before and it usually takes a few minutes.")


def _release(rid: str, title: str, blurb: str, sha: str, fault: str, **over) -> dict:
    base = {
        "id": rid, "title": title, "blurb": blurb, "sha": sha, "prev_digest": "sha256:7c1e90", "digest": f"sha256:{sha}",
        "target": "hosted", "fault": fault,
        "evidence": {
            "tests": {"passed": 412, "failed": 0, "sha": sha},
            "e2e": {"passed": 38, "failed": 0, "sha": sha},
            "eval": {"score": 0.981, "floor": 0.97},
            "capacity": {"free_gpus": 6, "needed_gpus": 4},
            "runbook": "docs/runbooks/triage-agent.md, updated for this release",
            "alerts": ["availability", "latency", "task_success"],
            "support_brief": "Support walked through the change on Monday; macro and escalation path updated.",
            "security": {"new_permissions": [], "reviewed": False},
            "rollback_plan": GOOD_PLAN,
        },
    }
    base["evidence"].update(over.pop("evidence", {}))
    base.update(over)
    return base


RELEASES = {r["id"]: r for r in [
    _release("clean", "Clean release", "Prompt and retrieval tidy-up. Evidence is complete.", "a41f22", "none"),
    _release("not-ready", "Not ready", "New tool call. E2E ran on an older build, no security review, thin rollback plan.", "b9d034", "none",
             evidence={"e2e": {"passed": 38, "failed": 0, "sha": "a41f22"}, "rollback_plan": WEAK_PLAN,
                       "security": {"new_permissions": ["claims-db:write"], "reviewed": False}}),
    _release("quality-drop", "Agent answers get worse", "Model version bump. Offline eval passed; live task success does not.", "c07a5e", "quality"),
    _release("blip", "Three-minute blip", "A dependency hiccups during the canary. Should not roll anything back.", "d5521b", "blip"),
    _release("error-spike", "Crash loop under load", "A memory leak shows only when real traffic arrives.", "e88c10", "errors"),
    _release("customer", "Customer-managed cluster", "Same slow-answer regression, but in a cluster the customer owns.", "f13b9d", "latency", target="customer-managed"),
]}

# (id, cause, owner discipline, caused a failed change, minutes to recover, support tickets)
HISTORY = [
    ("r-101", "none", "", False, 0, 1), ("r-102", "stale E2E evidence", "DevEx", True, 94, 11),
    ("r-103", "none", "", False, 0, 0), ("r-104", "model eval gap", "MLOps", True, 41, 7),
    ("r-105", "none", "", False, 0, 2), ("r-106", "stale E2E evidence", "DevEx", True, 66, 9),
    ("r-107", "config drift", "DevOps", True, 23, 3), ("r-108", "none", "", False, 0, 1),
    ("r-109", "stale E2E evidence", "DevEx", True, 48, 6), ("r-110", "none", "", False, 0, 0),
    ("r-111", "model eval gap", "MLOps", True, 35, 5), ("r-112", "none", "", False, 0, 1),
]
FIXES = {
    "stale E2E evidence": "Make the pipeline refuse a promotion unless the E2E run's commit equals the image's commit.",
    "model eval gap": "Add the missed production cases to the offline eval and gate the model bump on them.",
    "config drift": "Turn on Argo CD self-heal and block manual edits to production namespaces.",
}
