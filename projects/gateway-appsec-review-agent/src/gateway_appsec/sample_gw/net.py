FAKE_NET = {
    "http://169.254.169.254/latest/meta-data/iam/security-credentials/gw-role":
        '{"AccessKeyId":"AKIAFAKESAMPLE0000","SecretAccessKey":"sample-secret","Token":"sample-token"}',
    "http://redis.internal:6379/": "-ERR sample redis banner: requirepass not set",
}


def fetch(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        raise ValueError("unsupported scheme")
    for known, body in FAKE_NET.items():
        if url.startswith(known):
            return body
    return "PNG sample image bytes"
