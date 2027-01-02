"""The plain sentences of the page: what each promise needs on each cloud, and the note for a team."""
from golive import engine

NEEDS = {
    (1, "aws"): [
        "The access policy may grant only to fixed values, such as one organization or one private network.",
        "Or the bucket (a file store) or its account restricts public policies. The stricter of the two wins.",
        "A new bucket blocks public access unless the plan turns that off.",
    ],
    (1, "google"): [
        "No grant to allUsers (anyone) or allAuthenticatedUsers (anyone with a Google account).",
        "Or public access prevention is enforced, on the bucket or by the organization's own rule.",
        "\"inherited\" means the answer is in the organization's rule, which the plan does not show.",
    ],
    (2, "aws"): [
        "backup_retention_period is 7 days or more.",
        "The backups survive a deletion: deletion_protection is on, or delete_automated_backups is false.",
        "A final snapshot alone does not count: whoever deletes by hand can skip it.",
    ],
    (2, "google"): [
        "Point-in-time recovery: point_in_time_recovery_enabled for PostgreSQL, binary_log_enabled for MySQL.",
        "7 days of recovery logs or more.",
        ("settings.deletion_protection_enabled or retain_backups_on_delete is true. "
         "The top-level deletion_protection only stops Terraform."),
    ],
    (3, "aws"): [
        "The release role's trust policy tests the sub claim (who GitHub says is asking) for this one repository.",
        "No wildcard before the repository's name ends.",
    ],
    (3, "google"): [
        "The provider's condition or the member that may act as the release account names this one repository.",
        "A condition on the organization with a member ending in /* lets every repository of it release.",
    ],
}

FINE = {
    1: "Strangers cannot read {holds}.",
    2: "{Holds} can be brought back after a mistake.",
    3: "Only its own repository can release it.",
}
NONE = {1: "Has no stored files.", 2: "Has no database.", 3: "Has no release sign-in."}


def capital(text):
    return text[:1].upper() + text[1:]


def row_reason(rule, service, result):
    if result["verdict"] != "fine":
        return result["findings"][0]["reason"]
    if result["none"]:
        return NONE[rule]
    return FINE[rule].format(holds=service["holds"], Holds=capital(service["holds"]))


def note(rule, service, result, fixed_files):
    finding = result["findings"][0]
    name = service["name"].lower()
    if result["verdict"] == "stopped":
        first = f"today the {name} service would be stopped"
        line = f"The line that decides is {finding['attribute']} in {finding['address']}."
    else:
        first = f"we cannot yet tell from the plan of the {name} service whether it keeps it"
        line = f"The open point is {finding['attribute']} in {finding['address']}."
    files = " and ".join(fixed_files)
    return " ".join([
        f"Hi {service['team']} team, we want to make the rule \"{engine.RULES[rule]}\" binding, and {first}.",
        line,
        f"{finding['way_out'].rstrip('.')}; we planned that change in {files} and it passes.",
        "Nothing is blocked yet, so tell us if it does not fit how you work and we will sort it out together.",
    ])
