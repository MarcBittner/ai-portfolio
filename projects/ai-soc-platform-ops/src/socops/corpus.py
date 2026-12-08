RUNBOOKS = {
    "RB-deploy-rollback": {
        "title": "Investigations failing after an orchestrator or API release",
        "sections": {
            "Detect": "Investigation failure rate rises within minutes of an agent-orchestrator deploy in one cluster while the other cluster stays flat. "
                      "Cost per investigation climbs because failed tool calls are retried. Error logs name the new version.",
            "Mitigate": "Roll back the deployment in the affected cluster to the previous version with kubectl rollout "
            "undo. Do not roll back the other cluster. "
                        "Keep the failed image out of the next release train until the cause is known.",
            "Verify": "Failure rate returns under 2 percent and cost per investigation returns to its baseline within 10 minutes of the rollback.",
            "Escalate": "If the failure rate does not fall after the rollback, page the owning service team.",
        }},
    "RB-config-revert": {
        "title": "Investigations failing after an infrastructure-as-code apply",
        "sections": {
            "Detect": "A Terraform or Pulumi value in one cluster differs from the fleet baseline and was applied just before investigations failed. "
                      "Logs quote the changed key, for example a model rate limit or a worker replica cap.",
            "Mitigate": "Reapply the stack with the key set back to the fleet baseline value. Record the change request that pushed it.",
            "Verify": "Rate limit or pool messages stop and the failure rate falls within 5 minutes.",
            "Escalate": "If the value is intentional, page the stack owner before reverting.",
        }},
    "RB-provider-failover": {
        "title": "Model provider latency or timeouts",
        "sections": {
            "Detect": "Model provider p99 latency in one cluster is several times its baseline and rises before or with the investigation failure rate. "
                      "Logs show request timeouts against the provider.",
            "Mitigate": "Shift new investigations to the healthy cluster and its provider route. Do not restart workers in the affected cluster. "
                        "Open a ticket with the provider and page the platform on-call.",
            "Verify": "The healthy cluster stays under its failure threshold while traffic shifts.",
            "Escalate": "Page the platform on-call at once; the dependency is not ours to fix.",
        }},
    "RB-noisy-neighbor": {
        "title": "One tenant saturating shared investigation workers",
        "sections": {
            "Detect": "One tenant's alert intake rate is several times its baseline, worker CPU is high and other tenants "
            "in the cluster see slower time to verdict.",
            "Mitigate": "Throttle the noisy tenant's alert intake to a rate near its baseline. Tell the tenant owner. Leave other tenants untouched.",
            "Verify": "Worker CPU falls under 70 percent and victim tenant time to verdict returns under the threshold.",
            "Escalate": "If the tenant is a priority customer, page the account owner before throttling.",
        }},
    "RB-alert-tuning": {
        "title": "Flapping time-to-verdict alert",
        "sections": {
            "Detect": "The alert crosses its threshold briefly many times an hour, recovers on its own, "
                      "and earlier pages for the same alert and scope closed with no action.",
            "Mitigate": "Do not page again. Raise the threshold or require the condition to hold for five minutes, then review the alert after a week.",
            "Verify": "No page for the scope over the next seven days unless the condition holds.",
            "Escalate": "If a customer reported a slow verdict during a crossing, treat it as a real incident.",
        }},
    "RB-planned-work": {
        "title": "Alert during planned work",
        "sections": {
            "Detect": "A change record covers the alert, such as a replay of the detection team's red-team alert set, and "
            "the metric returned to baseline after the window.",
            "Mitigate": "No action. Acknowledge the page and link the change record.",
            "Verify": "Metric stays at baseline for the next 15 minutes.",
            "Escalate": "If the metric does not recover after the window closes, treat it as a real incident.",
        }},
    "RB-escalation": {
        "title": "Unclear cause or conflicting signals",
        "sections": {
            "Detect": "Two or more changes landed in the same cluster before the symptom, or no hypothesis explains the signals.",
            "Mitigate": "Do not guess. Page the incident commander with the evidence gathered and the hypotheses ruled in and out.",
            "Verify": "A human owns the incident within five minutes.",
            "Escalate": "Page the incident commander and the owner of each change.",
        }},
}

CAUSE_RUNBOOK = {
    "bad_deploy": "RB-deploy-rollback", "config_drift": "RB-config-revert",
    "dependency_failure": "RB-provider-failover", "noisy_neighbor": "RB-noisy-neighbor",
    "noisy_alert": "RB-alert-tuning", "false_alarm": "RB-planned-work", "ambiguous": "RB-escalation",
}

CAUSE_QUERY = {
    "bad_deploy": "investigations failing after orchestrator deploy cost retries roll back previous version",
    "config_drift": "iac apply value differs from fleet baseline reapply stack revert key rate limit",
    "dependency_failure": "model provider latency timeouts shift traffic healthy cluster platform on-call",
    "noisy_neighbor": "tenant saturating shared investigation workers throttle alert intake",
    "noisy_alert": "flapping alert crosses threshold briefly recovers no action tune threshold",
    "false_alarm": "alert during planned work change record red-team replay no action",
    "ambiguous": "unclear cause conflicting signals page incident commander",
}

CAUSE_LABEL = {
    "bad_deploy": "Bad deploy", "config_drift": "Config drift", "dependency_failure": "Dependency failure",
    "noisy_neighbor": "Noisy neighbor", "noisy_alert": "Noisy alert", "false_alarm": "False alarm",
    "ambiguous": "Unclear: escalated",
}
