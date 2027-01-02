"""Writes data/services.json (the typed-in records) and data/answers.json (answers written by hand, before the rules)."""
import json
from pathlib import Path

HERE = Path(__file__).parent
OWNER, OWNER_ID = "acme-sample", "48210377"

# number, id, name, team, cloud, what its stored files or rows are, account record
S = [
    ("invoice-files", "Invoice files", "Billing", "aws", "the invoices", {}),
    ("statement-files", "Quarterly statements", "Reporting", "aws", "the statements", {"on": True}),
    ("booking-database", "Booking database", "Booking", "aws", "the bookings", {}),
    ("photo-upload", "Photo upload", "Photos", "aws", "the uploaded photos", {}),
    ("sign-in-records", "Sign-in records", "Accounts", "aws", "the sign-in records", {}),
    ("search-exports", "Search exports", "Search", "aws", "the search exports", {}),
    ("support-attachments", "Support attachments", "Support", "aws", "the attachments", {}),
    ("delivery-proofs", "Delivery proofs", "Deliveries", "aws", "the delivery proofs", {}),
    ("receipt-archive", "Receipt archive", "Billing", "google", "the receipts", False),
    ("booking-calendar", "Booking calendar", "Booking", "google", "the calendar files", True),
    ("photo-thumbnails", "Photo thumbnails", "Photos", "google", "the thumbnails", False),
    ("customer-profiles", "Customer profiles", "Accounts", "google", "the profiles", False),
    ("search-suggestions", "Search suggestions", "Search", "google", "the suggestion files", None),
    ("help-images", "Help centre images", "Support", "google", "the help images", False),
    ("route-planner", "Route planner", "Deliveries", "google", "the routes", False),
    ("weekly-reports", "Weekly reports", "Reporting", "google", "the reports", False),
]


def account(cloud, value):
    if cloud == "aws":
        on = bool(value.get("on"))
        keys = ("block_public_acls", "ignore_public_acls", "block_public_policy", "restrict_public_buckets")
        return dict.fromkeys(keys, on)
    return None if value is None else {"public_access_prevention_enforced": value}


services = [
    {"id": i, "name": n, "team": t, "cloud": c, "holds": h,
     "repo": {"owner": OWNER, "name": i, "owner_id": OWNER_ID, "repo_id": str(911000100 + k)},
     "account": account(c, a)}
    for k, (i, n, t, c, h, a) in enumerate(S, 1)
]

# rule 1: no stored file can be read by strangers. rule 2: every database can be brought back.
# rule 3: only a service's own repository can release it.
F, X, U = "fine", "stopped", "unknown"
A = {
    "invoice-files": [(X, "one statement lets anyone read, and nothing blocks it"), (F, "has no database"),
                      (F, "the release role names this repository")],
    "statement-files": [(F, "the policy is public but the account restricts public buckets"),
                        (X, "14 days kept, but the backups are removed with the database and it can be deleted"),
                        (X, "the release role accepts every repository of the organization")],
    "booking-database": [(F, "has no stored files"), (F, "7 days kept and deletion protection on"),
                         (F, "the release role names this repository")],
    "photo-upload": [(U, "the policy is only known after apply and the bucket's own block is off"), (F, "has no database"),
                     (X, "the release role accepts any repository name of the organization")],
    "sign-in-records": [(F, "the policy is only known after apply but all four bucket settings are on"),
                        (U, "nobody set how many days of backups are kept"), (F, "the release role names this repository")],
    "search-exports": [(X, "the address condition covers half of all addresses"), (F, "has no database"),
                       (U, "the trust policy holds the ARN of a sign-in provider made in the same plan")],
    "support-attachments": [(X, "a public policy two modules down, with the block off"),
                            (X, "only 1 day of backups is kept"), (F, "the release role names this repository")],
    "delivery-proofs": [(F, "anyone only through one fixed private network"),
                        (F, "7 days kept and the backups outlive the database"), (F, "the release role names this repository")],
    "receipt-archive": [(X, "allUsers may read and nothing enforces prevention"),
                        (F, "PostgreSQL recovery to a point in time, 7 days, protected"),
                        (F, "the sign-in accepts only this repository's number")],
    "booking-calendar": [(F, "allUsers is listed but the project enforces prevention"),
                         (X, "only Terraform is stopped from deleting the database"),
                         (X, "any repository of the organization may act as the release account")],
    "photo-thumbnails": [(X, "any signed-in Google account may read"), (F, "has no database"),
                         (F, "the account may be used only by this repository's number")],
    "customer-profiles": [(F, "only a named service account may read"),
                          (X, "MySQL with the PostgreSQL setting and no binary log"),
                          (U, "who may act as the release account is only known after apply")],
    "search-suggestions": [(U, "allUsers may read and the project's record is missing"),
                           (U, "nobody set how many days of logs are kept"), (F, "the sign-in accepts only this repository")],
    "help-images": [(F, "allUsers is listed but the bucket enforces prevention"), (F, "has no database"),
                    (F, "the sign-in accepts only this repository's number")],
    "route-planner": [(F, "has no stored files"), (X, "no recovery to a point in time"),
                      (X, "no condition, and any GitHub repository may act as the release account")],
    "weekly-reports": [(X, "one of the readers added by a loop is allUsers"),
                       (F, "MySQL binary log, 7 days, backups kept after deletion"),
                       (F, "the sign-in accepts only this repository's number")],
}
answers = [{"service": s["id"], "rule": r, "expected": v, "why": w}
           for s in services for r, (v, w) in enumerate(A[s["id"]], 1)]

(HERE / "services.json").write_text(json.dumps(services, indent=1) + "\n")
(HERE / "answers.json").write_text(json.dumps(answers, indent=1) + "\n")
print(len(services), len(answers))
