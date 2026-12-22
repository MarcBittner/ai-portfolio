"""Access review across the clouds and data platforms, with the command that closes each gap."""

import sqlite3

from .store import AS_OF

# rule, severity, title, SQL condition over accounts
RULES = [
    ("leaver", "high", "Left the company, account still active", "employment = 'left company'"),
    ("admin_no_mfa", "high", "Admin without MFA", "admin = 1 AND mfa = 0"),
    ("seat_expired", "medium", "Workshop seat past its end date",
     "seat_expires IS NOT NULL AND seat_expires < :as_of"),
    ("old_key", "medium", "Access key older than 90 days", "key_age_days > 90"),
    ("idle_admin", "medium", "Admin rights unused for 90 days",
     "admin = 1 AND idle_days > 90 AND employment = 'active'"),
]


def command(rule: str, user: str, platform: str) -> str:
    if rule in ("leaver", "seat_expired"):
        return {
            "Snowflake": f'ALTER USER "{user}" SET DISABLED = TRUE;',
            "Databricks": f"databricks users patch <id-of-{user}> --json '{{\"Operations\": "
            '[{"op": "replace", "path": "active", "value": false}]}\'',
        }[platform]
    if rule == "admin_no_mfa":
        return (
            "aws iam attach-user-policy --user-name "
            f"{user} --policy-arn arn:aws:iam::<account>:policy/DenyAllWithoutMFA"
        )
    if rule == "old_key":
        return f"aws iam update-access-key --user-name {user} --access-key-id <old> --status Inactive"
    if rule == "idle_admin":
        return f"az role assignment delete --assignee {user}@example.com --role Owner"
    raise ValueError(rule)


def findings(db: sqlite3.Connection) -> list[dict]:
    out = []
    for rule, severity, title, where in RULES:
        rows = db.execute(
            f"SELECT id, user, platform FROM accounts WHERE ({where}) AND NOT EXISTS "
            "(SELECT 1 FROM fixed f WHERE f.account_id = accounts.id AND f.rule = :rule) "
            "ORDER BY user, platform",
            {"rule": rule, "as_of": AS_OF.isoformat()},
        ).fetchall()
        for account_id, user, platform in rows:
            out.append(
                {
                    "account_id": account_id,
                    "rule": rule,
                    "severity": severity,
                    "finding": title,
                    "user": user,
                    "platform": platform,
                    "command": command(rule, user, platform),
                }
            )
    return out


def mark_fixed(db: sqlite3.Connection, items: list[dict]) -> None:
    db.executemany(
        "INSERT OR IGNORE INTO fixed VALUES (?, ?)", [(i["account_id"], i["rule"]) for i in items]
    )
    db.commit()
