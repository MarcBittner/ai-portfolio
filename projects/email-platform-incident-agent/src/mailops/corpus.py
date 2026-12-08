RUNBOOKS = {
    "RB-deploy-rollback": {
        "title": "Send failures after a service deploy",
        "sections": {
            "Detect": "Send failure rate rises within minutes of a service deploy in one region while the other region stays flat. "
                      "Error logs name the new version.",
            "Mitigate": "Roll back the deploy in the affected region to the previous version. Do not roll back other regions. "
                        "Keep the failed version out of the next release train until the cause is known.",
            "Verify": "Send failure rate returns under 2 percent within 10 minutes of the rollback.",
            "Escalate": "If the send failure rate does not fall after the rollback, page the owning service team.",
        }},
    "RB-config-revert": {
        "title": "Send failures after a Terraform-applied config change",
        "sections": {
            "Detect": "A Terraform-managed variable in one region differs from the fleet baseline and was applied just before send failures rose. "
                      "Logs show rate limit or throttling messages quoting the value.",
            "Mitigate": "Revert the config key in that region to the fleet baseline value. Record the change request that pushed it.",
            "Verify": "Throttling messages stop and the send failure rate falls within 5 minutes.",
            "Escalate": "If the value is intentional, page the config owner before reverting.",
        }},
    "RB-postgres-failover": {
        "title": "Postgres write latency or pool exhaustion",
        "sections": {
            "Detect": "Postgres write p99 latency in one region is several times its baseline and rises before the send failure rate. "
                      "Logs show deadline exceeded or connection pool exhausted.",
            "Mitigate": "Drain the affected region and shift new sends to the healthy region. Do not restart services in the affected region. "
                        "Ask the database on-call to check the store.",
            "Verify": "Healthy region stays under its failure threshold while traffic shifts.",
            "Escalate": "Page the database on-call at once; the dependency is not ours to fix.",
        }},
    "RB-noisy-neighbor": {
        "title": "One tenant saturating shared send workers",
        "sections": {
            "Detect": "One tenant's request rate is several times its baseline, worker CPU is high and other tenants in the region see higher latency.",
            "Mitigate": "Throttle the noisy tenant to a rate limit near its baseline. Tell the tenant owner. Leave other tenants untouched.",
            "Verify": "Worker CPU falls under 70 percent and victim tenant p99 returns under the threshold.",
            "Escalate": "If the tenant is a paying priority tenant, page the account owner before throttling.",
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
            "Detect": "A maintenance window or IP warm-up change record covers the alert, and the metric returned to baseline after the window.",
            "Mitigate": "No action. Acknowledge the page and link the change record.",
            "Verify": "Metric stays at baseline for the next 15 minutes.",
            "Escalate": "If the metric does not recover after the window closes, treat it as a real incident.",
        }},
    "RB-escalation": {
        "title": "Unclear cause or conflicting signals",
        "sections": {
            "Detect": "Two or more changes landed in the same region before the symptom, or no hypothesis explains the signals.",
            "Mitigate": "Do not guess. Page the incident commander with the evidence gathered and the hypotheses ruled in and out.",
            "Verify": "A human owns the incident within five minutes.",
            "Escalate": "Page the incident commander and the owner of each change.",
        }},
}

CAUSE_RUNBOOK = {
    "bad_deploy": "RB-deploy-rollback", "config_drift": "RB-config-revert",
    "dependency_failure": "RB-postgres-failover", "noisy_neighbor": "RB-noisy-neighbor",
    "noisy_alert": "RB-alert-tuning", "false_alarm": "RB-planned-work", "ambiguous": "RB-escalation",
}

CAUSE_QUERY = {
    "bad_deploy": "send failures after service deploy roll back previous version",
    "config_drift": "dynamic config differs from fleet baseline revert key throttling",
    "dependency_failure": "postgres write latency pool exhausted drain region database on-call",
    "noisy_neighbor": "tenant saturating shared send workers throttle noisy",
    "noisy_alert": "flapping alert crosses threshold briefly recovers no action tune threshold",
    "false_alarm": "alert during planned maintenance IP warm-up change record no action",
    "ambiguous": "unclear cause conflicting signals page incident commander",
}

CAUSE_LABEL = {
    "bad_deploy": "Bad deploy", "config_drift": "Config drift", "dependency_failure": "Dependency failure",
    "noisy_neighbor": "Noisy neighbor", "noisy_alert": "Noisy alert", "false_alarm": "False alarm",
    "ambiguous": "Unclear: escalated",
}
