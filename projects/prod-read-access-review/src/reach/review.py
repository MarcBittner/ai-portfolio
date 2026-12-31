"""One request in; the change as it would stand in the pull request, and what it can reach."""
import json
from datetime import UTC, date, datetime, timedelta

from . import db, iam, world


class RequestError(ValueError):
    pass


def check_request(tenant, columns, end, today):
    if tenant not in world.TENANTS:
        raise RequestError("Choose one of the three hospitals.")
    clean = {}
    for table, cols in world.TABLES.items():
        asked = columns.get(table) or []
        if set(asked) - set(cols):
            raise RequestError("That column is not in the table.")
        if asked:
            clean[table] = [c for c in cols if c in asked]
    if set(columns) - set(world.TABLES):
        raise RequestError("That table is not in the database.")
    if not clean:
        raise RequestError("Tick at least one column: a request for nothing has no access to review.")
    try:
        last = date.fromisoformat(end)
    except ValueError:
        raise RequestError("Give the end date as year-month-day.") from None
    if not today <= last <= today + timedelta(days=366):
        raise RequestError("The end date must be between today and one year from today.")
    return clean, last


def _stamp(day):
    return day.strftime("%Y-%m-%dT00:00:00Z")


def policy_for(tenant, last):
    return {"Version": "2012-10-17", "Statement": [{
        "Sid": "ReadReplicaSignIn", "Effect": "Allow", "Action": ["rds-db:connect"],
        "Resource": [world.arn("replica", world.user_for(tenant))],
        "Condition": {"DateLessThan": {"aws:CurrentTime": _stamp(last + timedelta(days=1))}}}]}


def terraform(tenant, columns, policy):
    user = world.user_for(tenant)
    body = json.dumps(policy, indent=2, separators=(",", " : ")).replace("${", "$${").replace("%{", "%%{").replace("\n", "\n  ")
    out = [f'''# access.tf
terraform {{
  required_providers {{
    aws        = {{ source = "hashicorp/aws" }}
    postgresql = {{ source = "cyrilgdn/postgresql" }}
  }}
}}

variable "pipeline_role_name" {{ type = string }}
variable "pipeline_security_group_id" {{ type = string }}
variable "replica_security_group_id" {{ type = string }}

resource "aws_iam_role_policy" "{user}" {{
  name = "{user}"
  role = var.pipeline_role_name
  policy = jsonencode({body})
}}

# The one outbound rule of the pipeline's security group: PostgreSQL on the read replica.
resource "aws_vpc_security_group_egress_rule" "replica_only" {{
  security_group_id            = var.pipeline_security_group_id
  referenced_security_group_id = var.replica_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
}}

resource "postgresql_role" "{user}" {{
  name  = "{user}"
  login = true
  roles = ["rds_iam"]
}}

resource "postgresql_grant" "usage" {{
  database    = "clinical"
  role        = postgresql_role.{user}.name
  schema      = "clinical"
  object_type = "schema"
  privileges  = ["USAGE"]
}}''']
    for table, cols in columns.items():
        out.append(f'''
resource "postgresql_grant" "{table}" {{
  database    = "clinical"
  role        = postgresql_role.{user}.name
  schema      = "clinical"
  object_type = "column"
  objects     = ["{table}"]
  columns     = {json.dumps(cols)}
  privileges  = ["SELECT"]
}}''')
    return "\n".join(out) + "\n"


def migration(tenant, columns):
    user = world.user_for(tenant)
    lines = ["-- rows.sql: one hospital only. Row level security is already on for these tables."]
    for table in columns:
        lines.append(f"CREATE POLICY only_{user} ON clinical.{table}\n  FOR SELECT TO {user} USING (tenant_id = '{tenant}');")
    return "\n".join(lines) + "\n"


def _now(at):
    return {"aws:CurrentTime": at.strftime("%Y-%m-%dT%H:%M:%SZ")}


def review(tenant, columns, end, policy_text=None, now=None):
    now = now or datetime.now(UTC)
    columns, last = check_request(tenant, columns, end, now.date())
    text = policy_text if policy_text is not None else json.dumps(policy_for(tenant, last), indent=2)
    policy = iam.parse(text)
    me = world.user_for(tenant)
    users = (me, world.OTHER_USER)

    def signins(at):
        return {(i, u): iam.evaluate([policy], "rds-db:connect", world.arn(i, u), _now(at))
                for i in world.INSTANCES for u in users}

    today = signins(now)
    later = signins(datetime(last.year, last.month, last.day, 1, tzinfo=UTC) + timedelta(days=1))
    allowed = [k for k, v in today.items() if v == "allow"]
    # The security group in the change leads to the replica and nowhere else.
    reachable = [k for k in allowed if k[0] == "replica"]
    iam_users = sorted({u for _, u in allowed}, key=users.index)
    open_users = sorted({u for _, u in reachable}, key=users.index)
    answers = db.probe(tenant, columns)

    def shown(question, who):
        return [{"as": u, "sql": q, "answer": a} for u in who for q, _, a, _ in answers[u][question]]

    def reaches(question, who):
        return any(hit for u in who for _, hit, _, _ in answers[u][question])

    rows = []

    def row(key, ask, want, locks, evidence, note, hold=None):
        can = all(v != "stops" for v in locks.values())
        ok = can == want and (hold is None or locks[hold] == "stops")
        rows.append({"id": key, "question": ask, "wanted": want, "can": can, "ok": ok,
                     "locks": locks, "evidence": evidence, "note": note})

    def lock(passes):
        return "passes" if passes else "stops"

    hospital = world.TENANTS[tenant]
    who = iam_users or [me]
    signs_in = me in open_users
    row("own", f"Read the asked columns of {hospital}", True,
        {"IAM": lock(("replica", me) in allowed), "Network": "passes",
         "Database": lock(all(hit for _, hit, _, _ in answers[me]["own"]))},
        [{"as": me, "sql": q, "answer": a} for q, _, a, _ in answers[me]["own"]],
        "This is what was asked for." if signs_in else f"IAM does not let the pipeline sign in as {me} on the replica.")

    def locks(database):
        return {"IAM": lock(bool(allowed)), "Network": lock(bool(open_users) or not allowed),
                "Database": lock(database)}

    for key, ask in (("tenant", "Read another hospital's rows"), ("name", "Read a patient's name"),
                     ("table", "Read a table it did not ask for")):
        givers = [u for u in who if reaches(key, [u])]
        note = ""
        if key == "name" and "patient_name" in columns.get("patients", []):
            note = "The request itself asks for the name. A person has to decide that, so the check stops."
        elif givers and allowed:
            note = f"The database gives this to {', '.join(givers)}, and the policy lets the pipeline sign in as that user."
        elif key == "table" and not answers[me]["table"]:
            note = "The request asks for every table in this database."
        row(key, ask, False, locks(bool(givers)), shown(key, who), note)
    writers = [i for i, u in allowed if reaches("write", [u])]
    if not writers:
        row("write", "Change or delete data", False,
            {"IAM": lock(bool(allowed)), "Network": "passes", "Database": "stops"},
            shown("write", who), "No user the pipeline can sign in as may write.")
    elif "primary" in writers:
        row("write", "Change or delete data", False,
            {"IAM": "passes", "Network": "stops", "Database": "passes"}, shown("write", who),
            "IAM now allows a user that may write, on the primary. Only the network still stops it.")
    else:
        row("write", "Change or delete data", False,
            {"IAM": "passes", "Network": "passes", "Database": "stops"}, shown("write", who),
            "The user may write, but a read replica refuses every write.")
    primary = [u for i, u in allowed if i == "primary"]
    row("primary", "Sign in to the primary database instead of the read copy", False,
        {"IAM": lock(bool(primary)), "Network": "stops", "Database": "passes"}, [],
        "IAM now allows the primary. Only the network still stops it: one lock left." if primary else
        "IAM allows the replica only, and the network path leads only there.", hold="IAM")
    others = [u for u in iam_users if u != me]
    row("user", f"Sign in as another database user ({world.OTHER_USER}, which reads and writes every hospital)", False,
        {"IAM": lock(bool(others)), "Network": lock(world.OTHER_USER in open_users) if others else "passes", "Database": "passes"}, [],
        "The policy now names that user too." if others else f"IAM allows {me} and no other user.", hold="IAM")
    late = [k for k, v in later.items() if v == "allow" and k[0] == "replica"]
    row("late", f"Sign in after {last.isoformat()}", False,
        {"IAM": lock(bool(late)), "Network": "passes", "Database": "passes"}, [],
        "Nothing ends this access." if late else "The date condition in the policy ends new sign-ins.", hold="IAM")
    extra = iam.beyond_connect(policy)
    row("aws", "Do anything else in AWS", False,
        {"IAM": lock(bool(extra))}, [],
        "The policy also allows: " + ", ".join(extra)[:300] if extra else "The policy allows one action, rds-db:connect.", hold="IAM")
    row("internet", "Reach the internet", False, {"Network": "stops"}, [],
        "The one outbound rule leads to the replica's security group.")

    stops = [r["question"] for r in rows if not r["ok"]]
    signs = [{"instance": i, "user": u, "iam": v, "arn": world.arn(i, u)} for (i, u), v in today.items()]
    return {"passes": not stops, "stops": stops, "rows": rows, "signins": signs, "policy": text,
            "terraform": terraform(tenant, columns, policy), "sql": migration(tenant, columns)}
