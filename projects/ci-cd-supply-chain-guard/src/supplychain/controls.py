"""SOC 2 style control statements (own wording), the question an enterprise customer's reviewer asks, and the
rule that turns collected records into supporting evidence for a control that has no finding."""

from supplychain import estate

CONTROLS = {
    "CC6.1": ("Credentials and secrets are short-lived, scoped and owned",
              "How are CI secrets and cloud credentials stored, scoped and rotated?"),
    "CC6.2": ("Privileged access is reviewed on a schedule",
              "How often is access to CI and to the Mac fleet reviewed, and by whom?"),
    "CC6.3": ("Least privilege for people, pipelines and coding agents",
              "What can your coding agents and pipelines do in production without a human?"),
    "CC6.6": ("Customer workloads and build workloads are isolated",
              "How do you keep one customer's workloads and credentials apart from another's on shared hardware?"),
    "CC6.8": ("Only trusted, reviewed code and images run in the build",
              "How do you stop untrusted pull requests, actions or base images from running in your pipeline?"),
    "CC7.1": ("Host configuration baseline is enforced and attested",
              "How do you verify secure boot and device enrolment on every Mac host?"),
    "CC7.2": ("Security events are logged centrally and kept",
              "Which pipeline and host logs are collected, and for how long?"),
    "CC8.1": ("Releases are signed and traceable to a reviewed commit",
              "Are the artifacts you ship signed, and can you show which build produced them?"),
    "C1.1": ("Customer data is removed when a host is released",
             "What happens to customer data when a Mac host returns to the pool?"),
    "CC3.2": ("Risk assessment is performed and kept current", ""),
    "CC9.2": ("Vendors and subprocessors are reviewed", ""),
}
NOT_ASSESSED = {"CC3.2": "needs a risk register as an evidence source",
                "CC9.2": "needs a vendor inventory as an evidence source"}


def support(records: dict) -> dict[str, list[dict]]:
    """Positive evidence for controls that pass. Each rule must hold for every record or nothing is offered."""
    out: dict[str, list[dict]] = {}
    rev, logs, wipes = records["access_reviews"], records["log_sources"], records["tenant_wipes"]
    if rev and all(r["last_review_days_ago"] <= 90 and r["exceptions_closed"] for r in rev):
        out["CC6.2"] = [estate.json_evidence("evidence.json", "access_reviews", r["review"],
                                             ["last_review_days_ago", "reviewer", "exceptions_closed"]) for r in rev]
    if logs and all(s["central"] and s["retention_days"] >= 365 for s in logs):
        out["CC7.2"] = [estate.json_evidence("evidence.json", "log_sources", s["source"],
                                             ["central", "retention_days"]) for s in logs]
    if wipes and all(w["wipe_on_release"] and w["verified_days_ago"] <= 30 for w in wipes):
        out["C1.1"] = [estate.json_evidence("evidence.json", "tenant_wipes", w["pool"],
                                            ["wipe_on_release", "verified_days_ago"]) for w in wipes]
    return out
