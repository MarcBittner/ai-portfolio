import ipaddress
from urllib.parse import urlsplit


def check_destination(resolve, url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        return "only https destinations are allowed"
    addresses = resolve(parts.hostname)
    if not addresses:
        return "host does not resolve"
    if not all(ipaddress.ip_address(a).is_global for a in addresses):
        return "destination is not a public address"
    return None


def deliver_webhook(transport, resolve, url, payload):
    problem = check_destination(resolve, url)
    if problem:
        return {"delivered": False, "reason": problem}
    status = transport.post(url, payload)
    return {"delivered": True, "status": status}
