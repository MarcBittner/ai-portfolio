"""The containment steps that fit this estate, with what each breaks and the commands that do it."""
import json
import re
from shlex import quote as q

from . import iam
from .sim import STEP_MINUTES, WAITS, Case, World, without

DENY_ALL = {"Version": "2012-10-17", "Statement": [{"Effect": "Deny", "Action": "*", "Resource": "*"}]}


_OLDER = {"Version": "2012-10-17", "Statement": [{"Effect": "Deny", "Action": "*", "Resource": "*",
                                                  "Condition": {"DateLessThan": {"aws:TokenIssueTime": "NOW"}}}]}
# A key itself has no issue time, so this ends temporary sessions and leaves the owner's own key alone.
OLDER = q(json.dumps(_OLDER)).replace("NOW", "'\"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"'")


def trust_commands(role: str, trust: dict, *parties: str) -> list[str]:
    for who in parties:
        trust = without(trust, who)
    return [f"aws iam update-assume-role-policy --role-name {q(role)} --policy-document " + q(json.dumps(trust))]


def breaks(c: Case, *needs: str, minutes: bool) -> list[dict]:
    """Services that need one of these. minutes: down for a restart; otherwise until someone lifts the step."""
    return [{"service": s["name"], "minutes": s["minutes"] if minutes else None} for s in c.services
            if set(needs) & set(s["needs"])]


def catalogue(c: Case) -> dict[str, dict]:
    """Only for things the attacker can reach before the first step."""
    w, out = World(c), {}
    reach = {i.row for i in w.live()}

    def add(verb, name, label, about, commands, broken=(), aims="", who="", minutes=STEP_MINUTES):
        pid = f"{verb}:{name}" + (f":{who}" if who else "")
        out[pid] = {"id": pid, "verb": verb, "name": name, "who": who, "label": label, "about": about,
                    "commands": commands, "breaks": [b for b in broken if b["minutes"] != 0], "aims": aims,
                    "minutes": minutes}

    for n, h in c.hosts.items():
        if f"host:{n}" not in reach:
            continue
        i = q(h["id"])
        dump = q(json.dumps({"commands": ["avml /evidence/" + h["id"] + ".lime"]}))
        add("capture", n, f"Capture memory and disk of {n}", "Works only while the host runs and can still be reached.",
            [f"JOB=$(aws ssm send-command --instance-ids {i} --document-name AWS-RunShellScript "
             f"--parameters {dump} --query Command.CommandId --output text)",
             f'aws ssm wait command-executed --command-id "$JOB" --instance-id {i}',
             f"aws ec2 create-snapshots --instance-specification InstanceId={i} --description incident-evidence"])
        add("isolate", n, f"Move {n} to the quarantine security group",
            "Stops new connections. A connection that is already open stays open.",
            [f"aws ec2 modify-instance-attribute --instance-id {i} --groups {q(str(h.get('quarantine_group', 'sg-QUARANTINE')))}"],
            breaks(c, f"host:{n}", minutes=False), f"host:{n}")
        acl = q(str(h.get("network_acl", "acl-OF-THE-SUBNET")))
        add("cut", n, f"Block the subnet of {n} at the network ACL",
            "Ends open connections too, for each host in the subnet.",
            [f"aws ec2 create-network-acl-entry --network-acl-id {acl} --{d} --rule-number 1 --protocol=-1 "
             "--rule-action deny --cidr-block 0.0.0.0/0" for d in ("ingress", "egress")],
            breaks(c, f"host:{n}", f"subnet:{h['subnet']}", minutes=False), f"host:{n}")
        add("stop", n, f"Stop {n}", "Ends the shell. Memory that was not captured is gone.",
            [f"aws ec2 stop-instances --instance-ids {i}"], breaks(c, f"host:{n}", minutes=False), f"host:{n}")
    for n, r in c.roles.items():
        if f"role:{n}" not in reach:
            continue
        role = q(n)
        add("deny", n, f"Deny everything to {n}", "Ends its sessions and blocks new ones until you lift it.",
            [f"aws iam put-role-policy --role-name {role} --policy-name IncidentDenyAll --policy-document "
             + q(json.dumps(DENY_ALL))], breaks(c, f"role:{n}", minutes=False), f"role:{n}")
        add("revoke", n, f"Revoke open sessions of {n}", "Ends sessions opened until now. Whoever may take the role can take it again.",
            [f"aws iam put-role-policy --role-name {role} --policy-name AWSRevokeOlderSessions --policy-document {OLDER}"],
            breaks(c, f"role:{n}", minutes=True), f"role:{n}")
        parties = {}
        for s in iam.trust_allows(r["trust"]):
            for p in iam.aws_principals(s):
                acct = iam.account_of(p)
                if p == "*":
                    parties["anybody"] = "anybody"
                elif acct and acct not in c.known:
                    parties[acct] = f"account {acct}"
        if any(k == "github" and iam.trusts_repository(r["trust"], name)
               for k, name in (x.split(":", 1) for x in reach)):
            parties["github"] = "GitHub Actions"
        for who, words in parties.items():
            add("untrust", n, f"Remove {words} from the trust of {n}",
                "Nobody new comes in that way. Open sessions keep working.",
                trust_commands(n, r["trust"], who),
                breaks(c, f"role:{n}", minutes=False) if who == "github" else (), f"role:{n}", who=who)
    for n in c.users:
        mine = [i.key for i in w.live() if i.kind == "key" and i.name == n]
        if not mine:
            continue
        theirs = all(k in c.made_keys for k in mine)
        add("keysoff", n, f"Turn off the attacker's key of {n}",
            "Also ends session tokens made from the key. Role sessions it opened keep working.",
            [f"aws iam update-access-key --user-name {q(n)} --access-key-id {q(k)} --status Inactive" for k in mine]
            + [f"aws iam put-user-policy --user-name {q(n)} --policy-name RevokeOlderSessions --policy-document {OLDER}"],
            () if theirs else breaks(c, f"user:{n}", *(f"key:{k}" for k in mine), minutes=False), f"user:{n}")
        add("denyuser", n, f"Deny everything to the user {n}", "Makes each key of the user useless, also a new one.",
            [f"aws iam put-user-policy --user-name {q(n)} --policy-name IncidentDenyAll --policy-document "
             + q(json.dumps(DENY_ALL))],
            breaks(c, f"user:{n}", *(f"key:{k}" for k, v in c.keys.items() if v["user"] == n and k not in c.made_keys),
                   minutes=False), f"user:{n}")
    for n, s in c.secrets.items():
        if f"secret:{n}" not in reach:
            continue
        new = "new-" + re.sub(r"[^A-Za-z0-9_-]", "-", n) + ".txt"
        put = f"aws secretsmanager put-secret-value --secret-id {q(n)} --secret-string file://{new}"
        before = {
            "github": [f"# GitHub: revoke the old token for {plain(s['target'])} in its owner's settings, "
                       f"then make a new one in {new}"],
            "azure": [f"az ad app credential reset --id {q(c.azure.get(s['target'], {}).get('app_id', 'APP_ID'))} "
                      f"--query password --output tsv > {new}"],
            "gcp": [f"gcloud iam service-accounts keys create {new} --iam-account={q(s['target'])}",
                    f"gcloud iam service-accounts keys delete OLD_KEY_ID --iam-account={q(s['target'])}"],
        }.get(s["kind"], [f"# Set the new password in the target system and write it to {new}"])
        add("rotate", n, f"Rotate the secret {n}", "Useful only when the attacker can no longer read the new value.",
            [*before, put, f"rm {new}"], breaks(c, f"secret:{n}", minutes=True), f"secret:{n}")
    for n, a in c.azure.items():
        if f"azure:{n}" in reach:
            add("unassign", n, f"Remove the Azure role of {n}",
                "Makes a token that is still valid useless. Azure can take some minutes to apply it.",
                [f"az role assignment delete --assignee {q(a['app_id'])} --scope {q(a['scope'])}"],
                breaks(c, f"azure:{n}", minutes=False), f"azure:{n}")
    for n, g in c.gcp.items():
        if f"gcp:{n}" in reach:
            add("disable", n, f"Disable the GCP service account {n}", "Ends its keys and its short-lived tokens.",
                [f"gcloud iam service-accounts disable {q(n)} --project={q(g['project'])}"],
                breaks(c, f"gcp:{n}", minutes=False), f"gcp:{n}")
    for m in WAITS:
        add("wait", str(m), f"Wait {m} minutes", "Lets cloud tokens run out. The attacker keeps what is open meanwhile.",
            [f"sleep {m * 60}"], minutes=m)
    return out


def plain(text: str) -> str:
    return re.sub(r"[^\w./@-]", "_", text)
