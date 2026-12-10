"""The CI checks a configuration pull request has to pass. Plain code decides every verdict."""
from itcac import estate

PULL_REQUESTS = {
    "pr-41": {"title": "Require security keys for all admins", "author": "sam",
              "changes": {"okta.admin_factor": "webauthn"},
              "rollback": "Revert this commit; the pipeline restores push as the admin factor."},
    "pr-42": {"title": "Open file sharing so a vendor can upload", "author": "lena",
              "changes": {"gworkspace.external_sharing": "anyone"}, "rollback": ""},
    "pr-43": {"title": "Shorten sessions from 12 hours to 8", "author": "marco",
              "changes": {"okta.session_hours": 8},
              "rollback": "Revert this commit; sessions go back to 12 hours."},
    "pr-44": {"title": "Require macOS 14 or newer", "author": "priya",
              "changes": {"jamf.min_macos": 14},
              "rollback": "Revert this commit; macOS 13 can sign in again."},
    "pr-45": {"title": "Simplify sign-on policy", "author": "lena",
              "changes": {"okta.break_glass_excluded": False, "okta.chat_deprovisioning": False},
              "rollback": "Revert this commit."},
}


def validate(changes: dict) -> list[str]:
    errors = []
    if not changes:
        errors.append("the pull request changes nothing")
    for key, value in changes.items():
        spec = estate.SETTINGS.get(key)
        if not spec:
            errors.append(f"unknown setting {key}")
        elif "values" in spec:
            if not any(type(value) is type(v) and value == v for v in spec["values"]):
                errors.append(f"{key} must be one of {spec['values']}")
        else:
            lo, hi = spec["range"]
            if type(value) is not int or not lo <= value <= hi:
                errors.append(f"{key} must be a whole number from {lo} to {hi}")
    return errors


def security(key: str, new, old) -> str | None:
    """Why this value breaks the security baseline, or None."""
    if key == "okta.admin_factor" and new == "sms":
        return "SMS codes can be intercepted; admins may not use them"
    if key == "okta.break_glass_excluded" and new is False:
        return "emergency accounts would fall under the policy, so a bad policy could lock everyone out for good"
    if key == "okta.session_hours" and new > 24:
        return f"a {new}-hour session outlives the 24-hour limit"
    if key == "okta.chat_deprovisioning" and new is False:
        return "people who leave would keep their chat accounts"
    if key in ("jamf.filevault_required", "intune.bitlocker_required") and new is False:
        return "a lost laptop could be read without a password"
    if key == "gworkspace.external_sharing" and new == "anyone":
        return "any file could be shared with anyone on the internet"
    if key == "gworkspace.two_step_enforced" and new is False:
        return "a stolen password alone would open mail and files"
    return None


def impact(key: str, new, old) -> dict | None:
    """Who loses access the moment this applies."""
    if key == "okta.admin_factor" and new == "webauthn":
        out = [a["name"] for a in estate.ADMINS if not a["security_key"]]
        return {"affected": len(out), "of": len(estate.ADMINS), "who": f"admins with no security key enrolled: {', '.join(out)}",
                "first": "enroll a security key for each of them"}
    if key == "jamf.min_macos" and new > old:
        n = sum(v < new for v in estate.MACS)
        return {"affected": n, "of": len(estate.MACS), "who": f"Macs older than macOS {new}",
                "first": f"push the upgrade to those {n} Macs with a two-week deadline"}
    if key == "intune.grace_days" and new == 0:
        return {"affected": estate.WINDOWS_NONCOMPLIANT, "of": estate.WINDOWS_TOTAL, "who": "Windows laptops that are non-compliant today",
                "first": "fix compliance on those laptops"}
    return None


def run(pr: dict, git: dict) -> dict:
    errors = validate(pr["changes"])
    checks = [{"name": "Schema", "ok": not errors, "detail": "; ".join(errors) or "settings and values are valid"}]
    if errors:
        return {"verdict": "block", "checks": checks, "plan": [], "impacts": [], "reviewers": []}
    broken = [w for k, v in pr["changes"].items() if (w := security(k, v, git[k]))]
    checks.append({"name": "Security baseline", "ok": not broken, "detail": "; ".join(broken) or "no rule weakened"})
    has_rollback = len(pr.get("rollback", "").strip()) >= 12
    checks.append({"name": "Rollback written", "ok": has_rollback,
                   "detail": pr["rollback"] if has_rollback else "the pull request does not say how to undo it"})
    impacts = [i | {"setting": k} for k, v in pr["changes"].items() if (i := impact(k, v, git[k])) and i["affected"]]
    checks.append({"name": "Lockout impact", "ok": not impacts,
                   "detail": "; ".join(f"{i['affected']} of {i['of']} affected ({i['who']})" for i in impacts) or "nobody loses access"})
    reviewers = sorted({estate.OWNERS[k.split(".")[0]] for k in pr["changes"]})
    verdict = "block" if broken or not has_rollback else "stage" if impacts else "ready"
    plan = [f"{k}: {git[k]} -> {v}" if git[k] != v else f"{k}: already {v}" for k, v in pr["changes"].items()]
    return {"verdict": verdict, "checks": checks, "plan": plan, "impacts": impacts, "reviewers": reviewers}
