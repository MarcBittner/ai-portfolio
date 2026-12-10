RULE_ID = "Build.Secrets.ReadByHumanSession"
SEVERITY = "High"
LOG_TYPE = "build"
COVERS = "Production deploy secrets read by a person's session instead of a pipeline job."
MISSES = "A malicious change to the pipeline itself, which reads the secret as the job."


def rule(event, allow):
    if event["log"] != LOG_TYPE or event["action"] != "env.secret.read":
        return False
    if allow(event):
        return False
    return event["actor_type"] == "session" and event["target"].startswith("prod/")


def title(event):
    return f"{event['user']} read {event['target']} outside the pipeline from {event['network']}"


_BASE = {"log": "build", "action": "env.secret.read", "user": "t.user", "session": "s-0", "target": "prod/DEPLOY_TOKEN", "actor_type": "job",
         "signin_network": "ci-cloud", "network": "ci-cloud", "network_type": "hosting", "mfa": False, "device_managed": True}
TESTS = [
    ("pipeline job reading its own secret is quiet", _BASE, False),
    ("session reading a production secret", {**_BASE, "actor_type": "session", "network": "bulletproof-vps", "device_managed": False}, True),
    ("preview secrets are out of scope", {**_BASE, "actor_type": "session", "target": "preview/API_URL"}, False),
]
