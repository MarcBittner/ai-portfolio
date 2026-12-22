"""Invented teleradiology platform: hospitals, promises to clinicians, failure modes and the changes waiting to ship."""

SLOS = {
    "worklist": {
        "name": "Study reaches a radiologist",
        "promise": "A study a hospital sends is on a radiologist's worklist within 2 minutes.",
        "target": 0.995,
        "agreed_with": "Lead radiologist and clinical operations",
    },
    "viewer": {
        "name": "Images open",
        "promise": "When a radiologist opens a study, the images are on screen within 5 seconds.",
        "target": 0.995,
        "agreed_with": "Reading radiologists",
    },
    "report": {
        "name": "Report gets back",
        "promise": "A signed report reaches the hospital within 5 minutes.",
        "target": 0.999,
        "agreed_with": "Clinical operations and commercial",
    },
}

# name, studies per hour by day, share that are urgent (suspected stroke or bleed)
HOSPITALS = {
    "cedar": ("Cedar Valley Emergency", 14, 0.30),
    "harbor": ("Harbor Point Medical", 10, 0.20),
    "mesa": ("Mesa County General", 6, 0.25),
    "pine": ("Pine Ridge Critical Access", 2, 0.30),
    "lakeside": ("Lakeside Imaging", 8, 0.02),
}

SCENARIOS = {
    "normal": {
        "label": "Normal day",
        "started_min_ago": 0,
        "hits": {},
        "broken": "Nothing is broken. Every hospital can send studies and get reports.",
        "first_action": "No action. Review the error budget before the next release.",
        "clinical": "All teleradiology services are working normally. Nothing for you to do.",
    },
    "bad_rollout": {
        "label": "A worklist release is failing in one zone",
        "started_min_ago": 35,
        "hits": {"worklist": {"cedar": 0.34, "harbor": 0.34, "mesa": 0.34, "pine": 0.34, "lakeside": 0.34}},
        "broken": "The new worklist pods in one zone drop new studies. About one study in three is late.",
        "first_action": "Roll the worklist deployment back to the previous revision, then replay the dropped studies.",
        "clinical": "Some new studies are reaching the worklist late. If you expect an urgent study and do not see it within 2 minutes, call clinical operations. We are reversing this morning's update.",
    },
    "report_link": {
        "label": "Reports to one hospital have stopped",
        "started_min_ago": 42,
        "hits": {"report": {"mesa": 1.0}},
        "broken": "The report interface at Mesa County General has stopped acknowledging. Signed reports are queued and safe.",
        "first_action": "Clinical operations phones urgent results to Mesa. Hold the queue, restart the interface with the hospital, then resend in order.",
        "clinical": "Signed reports are not arriving at Mesa County General. Reading is unaffected. Please phone urgent findings to the emergency department until we confirm delivery is back.",
    },
    "triage_gpu": {
        "label": "AI triage has no GPUs",
        "started_min_ago": 25,
        "hits": {},
        "broken": "AI triage is down. Studies still reach the worklist and open normally, in arrival order instead of urgency order.",
        "first_action": "Keep the worklist running without triage (designed fallback). Restore the GPU node pool in working hours.",
        "clinical": "The AI urgency flag is unavailable. Your worklist is in arrival order, so please check the emergency studies first. All images and reports are working.",
        "degraded": "AI urgency ordering is off. Worklist is in arrival order.",
    },
    "zone_loss": {
        "label": "One cloud zone is lost",
        "started_min_ago": 9,
        "hits": {"viewer": {"cedar": 0.12, "harbor": 0.12, "mesa": 0.12, "pine": 0.12, "lakeside": 0.12}},
        "broken": "A zone is gone. Pods were spread across three zones, so service continues; some image loads are slow while caches refill.",
        "first_action": "Confirm replacement pods are ready in the other two zones. Do not fail over the database by hand.",
        "clinical": "Some images are slow to open for the first time. Nothing is lost and reading can continue.",
        "degraded": "Some images are slow to open while the lost zone is replaced.",
    },
}

CHANGES = {
    "worklist_sort": {"label": "Worklist: new sorting rules", "slos": ["worklist"], "fix": False},
    "viewer_cache": {"label": "Viewer: larger image cache", "slos": ["viewer"], "fix": False},
    "hl7_retry": {"label": "Report delivery: retry and alert when a hospital stops acknowledging", "slos": ["report"], "fix": True},
    "gke_upgrade": {"label": "Kubernetes node pool upgrade", "slos": ["worklist", "viewer", "report"], "fix": False},
}

# failed checks already spent in the last 28 days, per promise
HISTORY_BAD = {"worklist": 31, "viewer": 66, "report": 9}
