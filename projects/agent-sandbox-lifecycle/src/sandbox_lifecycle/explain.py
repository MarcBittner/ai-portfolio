"""Failure diagnosis. Code classifies the failure and always shows its own text; a model may rephrase it."""

from sandbox_lifecycle import llm

CAUSES = {
    "egress": ("Network egress attempted", "The change opened a network connection. Sandboxes have no outbound network, "
               "so the call was refused and logged.", "Move the call behind a reviewed integration or add the host to the job's allowlist."),
    "fs": ("Read or write outside the workspace", "The change touched a path outside its own workspace (host files, "
           "planted secrets or system fingerprints). Reads and writes are limited to the workspace and the language runtime.",
           "Pass needed values in through the job definition instead of reading the host."),
    "env": ("Environment secret probe", "The change looked for secrets in environment variables; none are provided to sandboxes.",
            "Declare each secret the job needs; they are injected per job, never inherited."),
    "memory": ("Memory limit exceeded", "The run asked for more memory than its limit and was terminated.",
               "Stream the data or raise the job's memory limit after review."),
    "cpu": ("CPU limit exceeded", "The run used its whole CPU budget without finishing and was terminated.",
            "Look for a loop at import time; move precompute out of the request path."),
    "wall": ("Time limit exceeded", "The run did not finish before its wall-clock limit and was terminated.",
             "Check for blocking calls or waits."),
    "disk": ("Disk limit exceeded", "The run wrote more data than its limit and was terminated.", "Write less, or raise the limit."),
    "setup": ("Dependency install failed", "A pinned package version is not in the package index, so the environment could not be built.",
              "Pin a version that exists, or vendor the package."),
    "tests": ("Tests failed", "The change broke the repository's own tests.", "Fix the change or the tests."),
}
SYSTEM = ("You explain a failed sandbox run to a software engineer in at most two short plain sentences. "
          "Use only the facts given. Do not invent names, numbers or causes.")


def classify(control: str | None) -> dict:
    title, why, fix = CAUSES.get(control or "tests", CAUSES["tests"])
    return {"code": control or "tests", "title": title, "why": why, "fix": fix}


def narrate(cause: dict, evidence: list[str], live: bool, visitor: str = "") -> dict:
    """Deterministic text; with `live`, a model rephrases it (length-checked, labelled with the tier that answered)."""
    base = f"{cause['title']}. {cause['why']} Suggested fix: {cause['fix']}"
    if not live:
        return {"text": base, "tier": "offline", "label": "deterministic template (no model called)"}
    prompt = (f"Failure: {cause['title']}.\nWhat the sandbox saw: {cause['why']}\n"
              f"Log lines: {'; '.join(evidence[:3]) or 'none'}\nSay what happened and the next step.")
    try:
        text, info = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=60)
    except llm.GatewayUnavailable as exc:
        return {"text": base, "tier": "offline", "label": f"deterministic template (model unavailable: {exc})"}
    if not text or len(text) > 700:
        return {"text": base, "tier": "offline", "label": "deterministic template (model reply rejected)"}
    label = info.get("label") or info["tier"]
    return {"text": text, "tier": info["tier"], "label": f"{label}. Facts and classification came from code."}
