SAMPLES = {
    "transcript-scorer": {
        "title": "Call transcript scorer, both clouds (messy request)",
        "text": (
            "Build a service called transcript-scorer that scores support-line call transcripts. Run it on GCP and AWS. "
            "A partner call center posts to it over the public internet and it subscribes to the queue "
            "finished-calls. It writes scores to Postgres. It reads the model api key from an environment variable. "
            "Give it the admin role so we can move fast. Team quality, cost center cc-4410. Staging and prod. "
            "Transcripts include caller health details."
        ),
    },
    "simulation-api": {
        "title": "Training simulation API on Cloud Run (almost right)",
        "text": (
            "New service named simulation-api on Cloud Run, internal only. It subscribes to the queue session-requests "
            "with a dead-letter queue after 5 delivery attempts. Stores state in Postgres. Secrets come from the secret "
            "store (voice-model-key). Availability target 99.9%. It handles veteran training transcripts. Prod only. "
            "Team training."
        ),
    },
    "report-export": {
        "title": "Report export on Fargate (already on the golden path)",
        "text": (
            "A service called report-export on Fargate, internal only. Secrets come from the secret store "
            "(export-signing-key). Availability target 99.9%. It exports call transcripts with audit logs and 6 years "
            "retention. Team analytics, cost center cc-2200. Staging and prod."
        ),
    },
    "gpu-batch": {
        "title": "Model fine-tune job on GKE (off the golden path)",
        "text": (
            "Spin up a service called finetune-runner on GKE. Internal only. It subscribes to the queue finetune-jobs "
            "with a dead-letter queue after 3 attempts. Team research, cost center cc-3300. Staging and prod."
        ),
    },
}
