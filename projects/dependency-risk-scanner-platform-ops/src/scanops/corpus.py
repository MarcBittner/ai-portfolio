RUNBOOKS = {
    "RB-deploy-rollback": {
        "title": "Scan failures after a scan-worker deploy",
        "sections": {
            "Detect": "Scan failure rate rises within minutes of a scan-worker deploy in one region while the other region stays flat. "
                      "Error logs name the new version and cost per scan climbs because failed scans are retried.",
            "Mitigate": "Roll back the deploy in the affected region to the previous version. Do not roll back other regions. "
                        "Keep the failed version out of the next release until the cause is known.",
            "Verify": "Scan failure rate returns under 2 percent and cost per scan under its baseline band within 10 minutes of the rollback.",
            "Escalate": "If the failure rate does not fall after the rollback, page the owning service team.",
        }},
    "RB-config-revert": {
        "title": "Backlog after a Terraform-applied autoscaler or timeout change",
        "sections": {
            "Detect": "A Terraform-managed variable in one region differs from the fleet baseline and was applied just before the backlog or failures began. "
                      "Autoscaler logs say desired workers are capped by the changed value and no source sends more than usual.",
            "Mitigate": "Revert the config key in that region to the fleet baseline value. Record the change request that pushed it. Do not add workers by hand.",
            "Verify": "Worker count follows demand again and queue depth falls within 10 minutes.",
            "Escalate": "If the value is intentional, page the config owner before reverting.",
        }},
    "RB-postgres-failover": {
        "title": "Postgres write latency or pool exhaustion in the result store",
        "sections": {
            "Detect": "Postgres write p99 latency in one region is several times its baseline and rises before the scan failure rate. "
                      "Logs show pool exhaustion or result write timeouts.",
            "Mitigate": "Shift new scans to the healthy region and ask the database on-call to check the store. "
                        "Do not add workers: each worker holds database connections and would make it worse.",
            "Verify": "Healthy region stays under its failure threshold while traffic shifts.",
            "Escalate": "Page the database on-call at once; the dependency is not ours to fix.",
        }},
    "RB-queue-capacity": {
        "title": "Scan backlog from one source flooding the queue",
        "sections": {
            "Detect": "One ingest source sends several times its usual rate, the worker pool sits at its maximum, queue depth climbs and p95 scan latency burns the SLO.",
            "Mitigate": "Raise the autoscaler maximum only to the size the blast-radius check allows: Postgres connections, node pool headroom and cost. "
                        "Throttle the flooding source to the capacity that remains. Leave other sources untouched.",
            "Verify": "Queue depth falls and p95 returns under the SLO; cost per scan stays inside its band.",
            "Escalate": "If the safe size cannot absorb the load even with the source throttled, page the database on-call about the connection budget.",
        }},
    "RB-alert-tuning": {
        "title": "Flapping p95 SLO alert",
        "sections": {
            "Detect": "The alert crosses its threshold briefly many times an hour, recovers on its own, "
                      "and earlier pages for the same alert and region closed with no action.",
            "Mitigate": "Do not page again. Require the condition to hold for five minutes, then review the alert after a week.",
            "Verify": "No page for the region over the next seven days unless the condition holds.",
            "Escalate": "If a customer reported slow scans during a crossing, treat it as a real incident.",
        }},
    "RB-planned-work": {
        "title": "Alert during planned work",
        "sections": {
            "Detect": "A maintenance window or load-test change record covers the alert, and the metric returned to baseline after the window.",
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
    "dependency_failure": "RB-postgres-failover", "queue_saturation": "RB-queue-capacity",
    "noisy_alert": "RB-alert-tuning", "false_alarm": "RB-planned-work", "ambiguous": "RB-escalation",
}

CAUSE_QUERY = {
    "bad_deploy": "scan failures after scan-worker deploy roll back previous version",
    "config_drift": "terraform variable differs from fleet baseline revert key autoscaler capped",
    "dependency_failure": "postgres write latency pool exhausted shift traffic database on-call",
    "queue_saturation": "source flooding scan queue worker pool at max blast-radius throttle source",
    "noisy_alert": "flapping alert crosses threshold briefly recovers no action hold five minutes",
    "false_alarm": "alert during planned load test maintenance change record no action",
    "ambiguous": "unclear cause conflicting signals page incident commander",
}

CAUSE_LABEL = {
    "bad_deploy": "Bad deploy", "config_drift": "Config drift", "dependency_failure": "Dependency failure",
    "queue_saturation": "Queue saturation", "noisy_alert": "Noisy alert", "false_alarm": "False alarm",
    "ambiguous": "Unclear: escalated",
}
