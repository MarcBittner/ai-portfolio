"""A synthetic day across identity, cloud and build logs. `truth` is the answer key; detections never read it."""


def _ev(eid, minute, log, action, user, session, network, signin, ntype, *, managed=True, target="", actor="session", truth="benign", story=""):
    return {"id": eid, "time": f"14:{minute:02d}", "log": log, "action": action, "user": user, "session": session, "network": network,
            "signin_network": signin, "network_type": ntype, "device_managed": managed, "mfa": True, "target": target, "actor_type": actor,
            "truth": truth, "story": story}


EVENTS = [
    # Stolen token: sign-in with MFA at home, then the same session from a rented server.
    _ev("e01", 2, "identity", "session.use", "dana.kim", "s-7f3a", "home-isp", "home-isp", "residential"),
    _ev("e02", 9, "identity", "session.use", "dana.kim", "s-7f3a", "bulletproof-vps", "home-isp", "hosting", managed=False, truth="attack", story="token-theft"),
    _ev("e03", 12, "cloud", "iam.CreateAccessKey", "dana.kim", "s-7f3a", "bulletproof-vps", "home-isp", "hosting", managed=False, target="key-9Q2", truth="attack",
        story="token-theft"),
    _ev("e04", 15, "build", "env.secret.read", "dana.kim", "s-7f3a", "bulletproof-vps", "home-isp", "hosting", managed=False, target="prod/DEPLOY_TOKEN", truth="attack",
        story="token-theft"),
    # Second intrusion: a thief on a residential proxy, so "block hosting providers" would not see it.
    _ev("e05", 21, "identity", "session.use", "lee.ortiz", "s-b210", "rented-proxy", "office-isp", "residential", managed=False, truth="attack", story="proxy-replay"),
    _ev("e06", 24, "cloud", "iam.CreateAccessKey", "lee.ortiz", "s-b210", "rented-proxy", "office-isp", "residential", managed=False, target="key-4TT", truth="attack",
        story="proxy-replay"),
    # Look-alikes that make the first version of the rules noisy.
    _ev("e07", 5, "identity", "session.use", "sam.wu", "s-1111", "corp-vpn", "home-isp", "corporate"),
    _ev("e08", 17, "identity", "session.use", "ari.cole", "s-2222", "corp-vpn", "office-isp", "corporate"),
    _ev("e09", 31, "identity", "session.use", "jo.brandt", "s-3333", "corp-vpn", "cafe-wifi", "corporate"),
    _ev("e10", 33, "cloud", "iam.CreateAccessKey", "jo.brandt", "s-3333", "corp-vpn", "cafe-wifi", "corporate", target="key-1AB"),
    _ev("e11", 38, "identity", "session.use", "max.field", "s-4444", "phone-carrier", "home-isp", "mobile"),
    _ev("e12", 40, "build", "env.secret.read", "ci-deploy", "job-881", "ci-cloud", "ci-cloud", "hosting", target="prod/DEPLOY_TOKEN", actor="job"),
    _ev("e13", 44, "build", "env.secret.read", "sam.wu", "s-1111", "corp-vpn", "home-isp", "corporate", target="preview/API_URL"),
]
BY_ID = {e["id"]: e for e in EVENTS}
SOURCES = ("identity", "cloud", "build")
