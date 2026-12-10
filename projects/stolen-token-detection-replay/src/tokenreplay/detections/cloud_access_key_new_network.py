RULE_ID = "Cloud.AccessKey.CreatedFromNewNetwork"
SEVERITY = "Critical"
LOG_TYPE = "cloud"
COVERS = "A long-lived cloud key minted by a session that has moved networks: persistence."
MISSES = "Reuse of a key that already exists. Needs key last-used telemetry, not collected here."


def rule(event, allow):
    if event["log"] != LOG_TYPE or event["action"] != "iam.CreateAccessKey":
        return False
    if allow(event):
        return False
    return event["network"] != event["signin_network"]


def title(event):
    return f"{event['user']} created access key {event['target']} from {event['network']}"


_BASE = {"log": "cloud", "action": "iam.CreateAccessKey", "user": "t.user", "session": "s-0", "target": "key-test", "signin_network": "home-isp",
         "network": "home-isp", "network_type": "residential", "mfa": True, "device_managed": True}
TESTS = [
    ("key made on the sign-in network is quiet", _BASE, False),
    ("key made from a hosting provider", {**_BASE, "network": "bulletproof-vps", "network_type": "hosting", "device_managed": False}, True),
]
