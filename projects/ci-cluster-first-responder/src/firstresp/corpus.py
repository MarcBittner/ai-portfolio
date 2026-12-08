RUNBOOKS = {
    "RB-release-rollback": {
        "title": "CI job failures after a runner or platform release",
        "sections": {
            "Detect": "CI job failure rate rises within minutes of a release (runner chart, device plugin, ingress) in one cluster "
                      "while the other cluster stays flat. "
                      "Job logs name the new version.",
            "Mitigate": "Roll the release back in the affected cluster to the previous version. Do not touch other clusters. "
                        "Hold the failed version out of the next upgrade window until the cause is known.",
            "Verify": "Job failure rate returns under 2 percent within 10 minutes of the rollback.",
            "Escalate": "If failures continue after the rollback, page the owner of the release.",
        }},
    "RB-config-revert": {
        "title": "CI job failures after a config change",
        "sections": {
            "Detect": "A runner or scheduler config value in one cluster differs from the fleet baseline and was changed just before failures rose. "
                      "Job logs quote the value.",
            "Mitigate": "Revert the config key in that cluster to the fleet baseline value. Record the change request that pushed it.",
            "Verify": "The limit messages stop and job failure rate falls within 5 minutes.",
            "Escalate": "If the value is intentional, ask the config owner before reverting.",
        }},
    "RB-dns-registry-dependency": {
        "title": "DNS or registry timeouts that sit outside our stack",
        "sections": {
            "Detect": "DNS lookup p99 in one cluster is several times its baseline and rises before or with job failures. "
                      "Job logs show lookup timeouts or image pull failures against an internal resolver or registry.",
            "Mitigate": "Shift new jobs to the healthy cluster by cordoning the runner pool in the affected cluster. "
                        "Do not restart workloads in the affected cluster. "
                        "Hand the evidence to the IT network on-call, who own the resolver.",
            "Verify": "The healthy cluster stays under its failure threshold while jobs shift.",
            "Escalate": "Page the IT network on-call at once; the resolver is not ours to fix.",
        }},
    "RB-noisy-namespace": {
        "title": "One namespace saturating shared runner nodes",
        "sections": {
            "Detect": "One namespace's job rate is several times its baseline, node CPU is high and other namespaces in the cluster wait longer for a runner.",
            "Mitigate": "Cap the noisy namespace at a job rate near its baseline. Tell the namespace owner. Leave other namespaces untouched.",
            "Verify": "Node CPU falls under 70 percent and victim queue wait returns under the threshold.",
            "Escalate": "If the namespace is a release-blocking pipeline, ask the release manager before capping.",
        }},
    "RB-alert-tuning": {
        "title": "Flapping queue-wait alert",
        "sections": {
            "Detect": "The alert crosses its threshold briefly many times an hour, recovers on its own, "
                      "and earlier pages for the same alert and scope closed with no action.",
            "Mitigate": "Do not page again. Raise the threshold or require the condition to hold for five minutes, then review the alert after a week.",
            "Verify": "No page for the scope over the next seven days unless the condition holds.",
            "Escalate": "If an engineer reported blocked work during a crossing, treat it as a real incident.",
        }},
    "RB-planned-work": {
        "title": "Alert during planned work",
        "sections": {
            "Detect": "A maintenance window or demo rehearsal change record covers the alert, and the metric returned to baseline after the window.",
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
    "bad_deploy": "RB-release-rollback", "config_drift": "RB-config-revert",
    "dependency_failure": "RB-dns-registry-dependency", "noisy_neighbor": "RB-noisy-namespace",
    "noisy_alert": "RB-alert-tuning", "false_alarm": "RB-planned-work", "ambiguous": "RB-escalation",
}

CAUSE_QUERY = {
    "bad_deploy": "job failures after release roll back previous version",
    "config_drift": "config differs from fleet baseline revert key limit",
    "dependency_failure": "dns lookup timeouts shift jobs healthy cluster IT network on-call",
    "noisy_neighbor": "namespace saturating shared runner nodes cap noisy",
    "noisy_alert": "flapping alert crosses threshold briefly recovers no action tune threshold",
    "false_alarm": "alert during planned maintenance rehearsal change record no action",
    "ambiguous": "unclear cause conflicting signals page incident commander",
}

CAUSE_LABEL = {
    "bad_deploy": "Bad release", "config_drift": "Config drift", "dependency_failure": "Dependency outside our stack",
    "noisy_neighbor": "Noisy namespace", "noisy_alert": "Noisy alert", "false_alarm": "False alarm",
    "ambiguous": "Unclear: escalated",
}
