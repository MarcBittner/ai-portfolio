"""Priority, escalation, first checks, change plan and ticket text. Plain rules, no model."""

RESTORE_TEST_LIMIT_DAYS = 90
REPO_LIMIT_PCT = 90
PRIORITY_RANK = {"P1": 0, "P2": 1, "P3": 2}

CHECKS = {
    "snapshot": [
        "Run 'vssadmin list writers' on the server and note any writer not in a Stable state",
        "Check free space on the volume that holds the snapshot",
        "Look for another backup or antivirus scan running in the same window",
    ],
    "space": [
        "Read repository capacity and the retention setting for each job stored there",
        "Find the chains that grew since last week",
        "Do not delete restore points without a senior engineer and the customer's approval",
    ],
    "agent": [
        "Check the device was powered on and online during the window",
        "Check the backup agent service is running and its version",
        "Ask the user's contact whether the device was replaced or is travelling",
    ],
    "network": [
        "Resolve the storage target name from the source server",
        "Test the file share port from the source server",
        "Check for a firewall or VPN change made since the last good run",
    ],
    "open_files": [
        "List the skipped files and confirm none belong to a database",
        "Confirm the next run picks them up",
    ],
    "capacity": [
        "Read repository capacity and retention for this job",
        "Project the date the repository fills at the current growth rate",
    ],
    "restore_test": [
        "Restore one file and one machine to an isolated network",
        "Record the time taken against the customer's RTO",
    ],
}


def cause(job):
    text = job["message"].lower()
    if job["result"] == "Success":
        if job["repo_used_pct"] >= REPO_LIMIT_PCT:
            return "capacity"
        return "restore_test" if job["restore_tested_days"] > RESTORE_TEST_LIMIT_DAYS else None
    if "snapshot" in text:
        return "snapshot"
    if "space" in text:
        return "space"
    if "agent" in text:
        return "agent"
    if "network" in text:
        return "network"
    return "open_files"


def rpo_breached(job):
    return job["last_good_hours"] > job["rpo_hours"]


def reasons(job):
    out = []
    if rpo_breached(job):
        over = job["last_good_hours"] - job["rpo_hours"]
        out.append(f"Recovery point is {job['last_good_hours']} h old against an RPO of {job['rpo_hours']} h "
                   f"({over} h over)")
    if job["failed_runs"] >= 2:
        out.append(f"{job['failed_runs']} runs in a row have failed")
    if job["repo_used_pct"] >= REPO_LIMIT_PCT:
        out.append(f"Repository is {job['repo_used_pct']}% full")
    if job["restore_tested_days"] > RESTORE_TEST_LIMIT_DAYS:
        out.append(f"No restore test for {job['restore_tested_days']} days (limit {RESTORE_TEST_LIMIT_DAYS})")
    return out


def priority(job):
    if rpo_breached(job) and (job["failed_runs"] >= 2 or job["repo_used_pct"] >= REPO_LIMIT_PCT):
        return "P1"
    if rpo_breached(job) or job["repo_used_pct"] >= REPO_LIMIT_PCT:
        return "P2"
    return "P3"


def escalation(job):
    """Who must be involved before the ticket can close, and why. Empty means the shift engineer can finish it."""
    out = []
    if rpo_breached(job) and job["failed_runs"] >= 2:
        out.append({"to": "Senior engineer", "why": "RPO is missed and the retry has already failed"})
    if cause(job) == "space":
        out.append({"to": "Senior engineer", "why": "Freeing space can remove restore points"})
    if rpo_breached(job):
        out.append({"to": "Customer contact", "why": "They should know how much work is at risk"})
    return out


CHANGES = {
    "space": {
        "title": "Extend the backup repository",
        "implement": ["Add the approved storage to the repository", "Rescan and rerun the failed job"],
        "validate": ["Job finishes with Success", "A test file restores from the new restore point"],
        "rollback": ["Stop the job", "Detach the added storage if the rescan reports errors, keeping existing chains"],
    },
    "snapshot": {
        "title": "Restart the failed VSS writer service in a maintenance window",
        "implement": ["Restart the service that owns the writer", "Rerun the failed job"],
        "validate": ["'vssadmin list writers' shows Stable", "Job finishes with Success",
                     "Application opens for users"],
        "rollback": ["Restart the service again, or reboot in the window",
                     "Escalate if the application does not start"],
    },
}


def change_plan(job):
    plan = CHANGES.get(cause(job))
    if not plan:
        return None
    message = (f"We plan to work on {job['system']} in an agreed window. "
               "We will confirm the time with you first and tell you the result afterwards.")
    return {**plan, "communicate": [message]}


def customer_update(job, customer, state, next_update):
    system = job["system"]
    lines = [f"Hello {customer} team,", ""]
    if job["result"] == "Success":
        lines.append(f"The last backup of {system} succeeded. We found something to fix before it causes a failure.")
    elif job["result"] == "Warning":
        lines.append(f"The last backup of {system} finished with a warning. We are checking what was skipped.")
    else:
        lines.append(f"The last backup of {system} did not finish.")
    lines.append(f"The newest good copy is {job['last_good_hours']} hours old. The agreed limit is "
                 f"{job['rpo_hours']} hours" + (", so we are past it." if rpo_breached(job) else "."))
    if state == "escalated":
        lines.append("A senior engineer is now working on it with us.")
    elif state == "resolved":
        lines.append("The issue is resolved and we have closed the ticket.")
    else:
        lines.append("An engineer is working on it.")
    if state != "resolved":
        lines.append(f"You will hear from us again by {next_update}.")
    lines += ["", "Network Operations Center"]
    return "\n".join(lines)
