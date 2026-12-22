BLOCKED = ("localhost", "127.0.0.1", "169.254.")


def deliver_webhook(transport, resolve, url, payload):
    if any(word in url for word in BLOCKED):
        return {"delivered": False, "reason": "blocked destination"}
    status = transport.post(url, payload)
    return {"delivered": True, "status": status}
