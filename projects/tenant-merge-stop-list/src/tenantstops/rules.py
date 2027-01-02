"""What a move to another directory removes, as data: one rule, one sentence, one source each.

The sources were read through web search on January 2, 2027; the pages themselves were not reachable
from the build machine."""

TRANSFER = "https://learn.microsoft.com/en-us/azure/role-based-access-control/transfer-subscription"
MI_FAQ = "https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/managed-identities-faq"
APPS = "https://learn.microsoft.com/en-us/entra/identity-platform/app-objects-and-service-principals"

RULES = {
    "role_assignments": ("All role assignments (a role is a named set of rights) are deleted for good.", TRANSFER),
    "custom_roles": ("Custom roles are deleted and have to be made again.", TRANSFER),
    "managed_identity": (
        "Managed identities (sign-ins that Azure keeps for a program) are not made anew by themselves.", MI_FAQ),
    "key_vault": (("A key vault (a locked store for passwords and keys) must be told its new directory and "
                  "its access entries written again."), TRANSFER),
    "policy": ("Azure Policy rules are not carried over and are brought in again by hand.", TRANSFER),
    "aks": ("A Kubernetes cluster cannot move to another directory.", TRANSFER),
    "postgres_entra": ("PostgreSQL with Microsoft sign-in: switch it off, move, switch it on again.", TRANSFER),
    "app_registration": (
        ("Our reading: an app registration lives in a directory, not in a subscription, so it stays behind. "
        "The moved resource only knows programs that Main knows."), APPS),
    "cmk": ("Storage locked with a key from a vault that moves with it can end in an unrecoverable scenario.",
            TRANSFER),
}

# Kinds judged to need nothing beyond the rules above. This list is our judgement, not Microsoft's.
KNOWN_KINDS = {
    "microsoft.web/sites", "microsoft.storage/storageaccounts", "microsoft.keyvault/vaults",
    "microsoft.sql/servers", "microsoft.dbforpostgresql/flexibleservers", "microsoft.containerservice/managedclusters",
    "microsoft.cache/redis", "microsoft.operationalinsights/workspaces",
}
PLUMBING = {
    "microsoft.network/privateendpoints", "microsoft.network/localnetworkgateways",
    "microsoft.authorization/policyassignments",
}

ANY = None
ROLES = {
    # role: (kinds it opens, what the holder does)
    "Reader": (ANY, "look at"),
    "Contributor": (ANY, "change"),
    "Owner": (ANY, "run"),
    "Campsite Operator": (ANY, "restart and check"),
    "Storage Blob Data Reader": ({"microsoft.storage/storageaccounts"}, "read files in"),
    "Storage Blob Data Contributor": ({"microsoft.storage/storageaccounts"}, "save files in"),
    "Key Vault Secrets User": ({"microsoft.keyvault/vaults"}, "open passwords and keys in"),
    "Website Contributor": ({"microsoft.web/sites"}, "release a new version of"),
    "SQL DB Contributor": ({"microsoft.sql/servers"}, "write to"),
    "PostgreSQL Data Reader": ({"microsoft.dbforpostgresql/flexibleservers"}, "read"),
    "PostgreSQL Data Writer": ({"microsoft.dbforpostgresql/flexibleservers"}, "read and write"),
    "Azure Kubernetes Service RBAC Writer": ({"microsoft.containerservice/managedclusters"}, "change"),
}
