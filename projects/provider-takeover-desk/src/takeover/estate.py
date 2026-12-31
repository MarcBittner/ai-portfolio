"""A made-up estate that an outside provider runs in Azure and AWS."""

PROVIDER = "provider"
OWN = "us"


def step(id, title, how, needs=()):
    return {"id": id, "title": title, "how": how, "needs": list(needs)}


def tie(what, breaks, fixed_by):
    return {"what": what, "breaks": breaks, "fixed_by": fixed_by}


WORKLOADS = [
    {
        "id": "claims-api",
        "name": "Claims intake API",
        "cloud": "Azure",
        "runs": "App Service and Azure SQL behind a private endpoint",
        "ties": [
            tie("The only Owner of the subscription is the provider's group", "Nobody on our side can change access, so the subscription is locked out", "claims-owner"),
            tie("The nightly SQL export runs as the provider's service principal", "Backups stop the first night and nothing alerts", "claims-backup"),
            tie("The last restore test has no record", "A backup nobody has restored may not restore", "claims-restore"),
            tie("Deployments run from the provider's pipeline", "No release or hotfix can go out", "claims-pipeline"),
        ],
        "steps": [
            step("claims-owner", "Make our platform group eligible for Owner through PIM", "Entra ID > PIM: add an eligible assignment with approval and MFA. Keep two break-glass accounts."),
            step("claims-backup", "Move the SQL export to a managed identity of ours", "Create a user-assigned identity, grant it on the database and storage account, switch the job, run it once.", ["claims-owner"]),
            step("claims-restore", "Restore last night's export into an empty database", "Restore, compare row counts, write down the minutes it took.", ["claims-backup"]),
            step("claims-pipeline", "Move the pipeline to our repository with federated credentials", "OIDC federation to a new app registration: no stored secret. Deploy one no-change release.", ["claims-owner"]),
        ],
        "imports": [
            ("azurerm_resource_group.claims", "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/rg-claims-prod"),
            ("azurerm_mssql_server.claims", "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/rg-claims-prod/providers/Microsoft.Sql/servers/sql-claims-prod"),
            ("azurerm_private_endpoint.claims_sql", "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/rg-claims-prod/providers/Microsoft.Network/privateEndpoints/pe-claims-sql"),
        ],
        "desk": ["Users see a 503: check App Service health, then the private DNS zone for the SQL endpoint.", "Release needed: only the platform group approves the production stage."],
    },
    {
        "id": "documents",
        "name": "Member document store",
        "cloud": "AWS",
        "runs": "S3, a Lambda indexer and CloudWatch alarms",
        "ties": [
            tie("The indexer's role can be assumed from the provider's AWS account", "The provider keeps a way in after the contract ends", "docs-trust"),
            tie("The bucket's KMS key is administered only by the provider's role", "The key policy cannot be changed and the documents cannot be re-shared", "docs-kms"),
            tie("Alarms email the provider's help desk", "Failures are reported to people who no longer act on them", "docs-alarms"),
        ],
        "steps": [
            step("docs-kms", "Add our admin role to the KMS key policy", "Do this first, while the provider can still edit the policy."),
            step("docs-trust", "Remove the provider's account from the role trust policy", "Check CloudTrail AssumeRole events for 30 days, then remove the principal.", ["docs-kms"]),
            step("docs-alarms", "Point alarms at our on-call topic and test one", "Change the SNS subscription, then set one alarm to ALARM by hand."),
        ],
        "imports": [
            ("aws_s3_bucket.documents", "example-member-documents"),
            ("aws_lambda_function.indexer", "document-indexer"),
            ("aws_iam_role.indexer", "document-indexer-role"),
        ],
        "desk": ["A document is missing: search the indexer log group for its key before re-uploading.", "Access denied on a file: check the KMS key policy, not only the bucket policy."],
    },
    {
        "id": "desktops",
        "name": "Virtual desktops for claims staff",
        "cloud": "Azure",
        "runs": "Azure Virtual Desktop host pool with profiles on Azure Files",
        "ties": [
            tie("The golden image lives in the provider's subscription", "New session hosts cannot be built", "avd-image"),
            tie("The site-to-site VPN key is held only by the provider", "After any tunnel rebuild, desktops lose the on-premises file server", "avd-vpn"),
            tie("The Service Desk has no runbook for stuck sessions", "Every stuck session waits for one senior engineer", "avd-runbook"),
        ],
        "steps": [
            step("avd-image", "Copy the image to our compute gallery and build one host from it", "Azure Compute Gallery in our subscription; sign in to the new host with a test user."),
            step("avd-vpn", "Rotate the VPN key and store it in our Key Vault", "Change both ends in one window, confirm the tunnel reconnects."),
            step("avd-runbook", "Write the stuck-session runbook and have the desk try it", "A desk technician follows it on a test session without help."),
        ],
        "imports": [
            ("azurerm_virtual_desktop_host_pool.claims", "/subscriptions/00000000-0000-0000-0000-000000000002/resourceGroups/rg-avd/providers/Microsoft.DesktopVirtualization/hostPools/hp-claims"),
            ("azurerm_storage_account.profiles", "/subscriptions/00000000-0000-0000-0000-000000000002/resourceGroups/rg-avd/providers/Microsoft.Storage/storageAccounts/stavdprofilesexample"),
        ],
        "desk": ["Stuck session: drain the host, log the user off from the host pool, check the profile lock on the file share.", "Black screen at sign-in: check free space on the profile share first."],
    },
]
