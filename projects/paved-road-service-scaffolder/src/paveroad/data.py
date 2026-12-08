SAMPLES = {
    "payout-webhook": {
        "title": "Payout status webhook (messy request)",
        "text": (
            "Build a service called payout-status-webhook. It receives status callbacks from our sponsor bank "
            "over the public internet and subscribes to the topic payout-events to reconcile them. It writes to "
            "Postgres on Cloud SQL and publishes ledger updates to the topic ledger-events. It reads the bank "
            "api key from an environment variable. Give its service account the editor role so it can get going. "
            "Team payments, cost center cc-4410. Staging and prod. It moves payout money, so treat the data as "
            "financial."
        ),
    },
    "disbursement-worker": {
        "title": "Card disbursement worker (almost right)",
        "text": (
            "New service named card-disbursement-worker, runs on Cloud Run, internal only, called by the "
            "dispatcher. It subscribes to the topic disbursement-requests with a dead-letter queue after 5 "
            "delivery attempts and publishes to disbursement-results. Stores state in Cloud SQL. Secrets come "
            "from Secret Manager (card-network-key). Availability target 99.9% with a synthetic check. "
            "Financial data. Prod only. Team cards."
        ),
    },
    "ledger-export": {
        "title": "Ledger export job (already on the paved road)",
        "text": (
            "A service called ledger-export-job on Cloud Run, internal ingress. It reads from BigQuery and "
            "publishes to the topic ledger-exports. Secrets in Secret Manager (export-signing-key). SLO 99.9% "
            "availability and a synthetic check. Financial data with audit logs and 7 years retention. Team "
            "finance-eng, cost center cc-2200. Staging and prod."
        ),
    },
    "fraud-scorer": {
        "title": "Fraud scorer on GKE (off the paved road)",
        "text": (
            "Spin up a service called fraud-scorer on GKE. Internal only. It subscribes to the topic "
            "txn-scoring-requests, dead-letter after 3 attempts, and uses Firestore. Secrets come from Secret "
            "Manager (model-api-key). Uptime 99.5% with a synthetic check. Financial data with audit logs and "
            "7 years retention. Team risk, cost center cc-3300. Staging and prod."
        ),
    },
}
