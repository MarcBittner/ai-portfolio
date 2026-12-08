RUNBOOKS = {
    "RB-deploy-rollback": {
        "title": "Retry spike after a service deploy",
        "sections": {
            "Detect": "Workflow task retry rate rises within minutes of a service deploy in one cell while the other cell stays flat. "
                      "Error logs name the new version.",
            "Mitigate": "Roll back the deploy in the affected cell to the previous version. Do not roll back other cells. "
                        "Keep the failed version out of the next release train until the cause is known.",
            "Verify": "Retry rate returns under 2 percent within 10 minutes of the rollback.",
            "Escalate": "If the retry rate does not fall after the rollback, page the owning service team.",
        }},
    "RB-config-revert": {
        "title": "Retry spike after a dynamic config change",
        "sections": {
            "Detect": "A dynamic config value in one cell differs from the fleet baseline and was changed just before retries rose. "
                      "Logs show rate limit or throttling messages quoting the value.",
            "Mitigate": "Revert the config key in that cell to the fleet baseline value. Record the change request that pushed it.",
            "Verify": "Throttling messages stop and retry rate falls within 5 minutes.",
            "Escalate": "If the value is intentional, page the config owner before reverting.",
        }},
    "RB-persistence-failover": {
        "title": "Persistence latency or pool exhaustion",
        "sections": {
            "Detect": "Persistence p99 latency in one cell is several times its baseline and rises before the workflow retry rate. "
                      "Logs show deadline exceeded or connection pool exhausted.",
            "Mitigate": "Drain the affected cell and shift new workflows to the healthy cell. Do not restart services in the affected cell. "
                        "Ask the database on-call to check the store.",
            "Verify": "Healthy cell stays under its retry threshold while traffic shifts.",
            "Escalate": "Page the database on-call at once; the dependency is not ours to fix.",
        }},
    "RB-noisy-neighbor": {
        "title": "One namespace saturating shared shards",
        "sections": {
            "Detect": "One namespace's request rate is several times its baseline, shard CPU is high and other namespaces in the cell see higher latency.",
            "Mitigate": "Throttle the noisy namespace to a rate limit near its baseline. Tell the namespace owner. Leave other namespaces untouched.",
            "Verify": "Shard CPU falls under 70 percent and victim namespace p99 returns under the threshold.",
            "Escalate": "If the namespace is a paying priority tenant, page the account owner before throttling.",
        }},
    "RB-alert-tuning": {
        "title": "Flapping latency alert",
        "sections": {
            "Detect": "The alert crosses its threshold briefly many times an hour, recovers on its own, "
                      "and earlier pages for the same alert and scope closed with no action.",
            "Mitigate": "Do not page again. Raise the threshold or require the condition to hold for five minutes, then review the alert after a week.",
            "Verify": "No page for the scope over the next seven days unless the condition holds.",
            "Escalate": "If a customer reported impact during a crossing, treat it as a real incident.",
        }},
    "RB-planned-work": {
        "title": "Alert during planned work",
        "sections": {
            "Detect": "A maintenance window or load test change record covers the alert, and the metric returned to baseline after the window.",
            "Mitigate": "No action. Acknowledge the page and link the change record.",
            "Verify": "Metric stays at baseline for the next 15 minutes.",
            "Escalate": "If the metric does not recover after the window closes, treat it as a real incident.",
        }},
    "RB-escalation": {
        "title": "Unclear cause or conflicting signals",
        "sections": {
            "Detect": "Two or more changes landed in the same cell before the symptom, or no hypothesis explains the signals.",
            "Mitigate": "Do not guess. Page the incident commander with the evidence gathered and the hypotheses ruled in and out.",
            "Verify": "A human owns the incident within five minutes.",
            "Escalate": "Page the incident commander and the owner of each change.",
        }},
}

CAUSE_RUNBOOK = {
    "bad_deploy": "RB-deploy-rollback", "config_drift": "RB-config-revert",
    "dependency_failure": "RB-persistence-failover", "noisy_neighbor": "RB-noisy-neighbor",
    "noisy_alert": "RB-alert-tuning", "false_alarm": "RB-planned-work", "ambiguous": "RB-escalation",
}

CAUSE_QUERY = {
    "bad_deploy": "retry spike after service deploy roll back previous version",
    "config_drift": "dynamic config differs from fleet baseline revert key throttling",
    "dependency_failure": "persistence latency pool exhausted drain cell database on-call",
    "noisy_neighbor": "namespace saturating shared shards throttle noisy",
    "noisy_alert": "flapping alert crosses threshold briefly recovers no action tune threshold",
    "false_alarm": "alert during planned maintenance load test change record no action",
    "ambiguous": "unclear cause conflicting signals page incident commander",
}

CAUSE_LABEL = {
    "bad_deploy": "Bad deploy", "config_drift": "Config drift", "dependency_failure": "Dependency failure",
    "noisy_neighbor": "Noisy neighbor", "noisy_alert": "Noisy alert", "false_alarm": "False alarm",
    "ambiguous": "Unclear: escalated",
}
