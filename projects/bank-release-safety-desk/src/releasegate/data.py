"""Synthetic change requests for an account-opening platform shared by many bank tenants."""

SAMPLES = {
    "month-end-migration": {
        "title": "Friday month-end schema migration (risky)",
        "text": ("Deploy account-opening-api v2.41 to production. It includes a Postgres migration that adds a NOT NULL column to the accounts table "
                 "(about 38 million rows) and drops the legacy ssn_hash index. It goes to all 112 bank tenants at once. "
                 "Planned for Friday 4:30pm Pacific, which is month end. Rollback is to revert the image. "
                 "It was tested in staging with 10 thousand rows. It also adds 4 m5.xlarge nodes."),
    },
    "limit-config": {
        "title": "One tenant's ACH limit (low risk)",
        "text": ("Change the ach-limit config for one bank tenant, from 250000 to 500000 dollars. There is no code or schema change. "
                 "It sits behind a feature flag and applies to a single tenant. Planned Tuesday 10:00am Pacific. "
                 "Rollback is to flip the flag back, tested last week."),
    },
    "iam-and-nodes": {
        "title": "Terraform: wide IAM and new nodes",
        "text": ("Terraform change for document-upload-service: it grants its role iam:* on the production account so it can create its own buckets, "
                 "and adds 6 m5.2xlarge nodes to the production cluster. It applies to all tenants. Planned Wednesday 2pm Pacific. "
                 "Rollback is terraform revert, tested in staging."),
    },
    "library-bump": {
        "title": "Dependency bump, ringed rollout (clean)",
        "text": ("Upgrade the identity-check-client library in kyc-adapter v3.8 from 4.2 to 4.3. Code only, no schema change. "
                 "Rolled out by tenant ring, pilot bank first, behind a feature flag. Planned Tuesday 10:00am Pacific. "
                 "Rollback is to revert the image, tested in staging under load."),
    },
}
