RULE_ID = "Identity.SessionToken.NewNetwork"
SEVERITY = "High"
LOG_TYPE = "identity"
COVERS = "A session token used from a network other than the one that completed sign-in."
MISSES = "A thief who proxies through the victim's own network provider."


def rule(event, allow):
    if event["log"] != LOG_TYPE or event["action"] != "session.use":
        return False
    if allow(event):
        return False
    return event["network"] != event["signin_network"]


def title(event):
    return f"Session {event['session']} of {event['user']} used from {event['network']} after sign-in on {event['signin_network']}"


_BASE = {"log": "identity", "action": "session.use", "user": "t.user", "session": "s-0", "signin_network": "home-isp", "network": "home-isp",
         "network_type": "residential", "mfa": True, "device_managed": True}
TESTS = [
    ("same network is quiet", _BASE, False),
    ("token replayed from a hosting provider", {**_BASE, "network": "bulletproof-vps", "network_type": "hosting", "device_managed": False}, True),
    ("passing MFA at sign-in does not excuse a replay", {**_BASE, "network": "rented-proxy", "network_type": "residential", "mfa": True, "device_managed": False}, True),
]
