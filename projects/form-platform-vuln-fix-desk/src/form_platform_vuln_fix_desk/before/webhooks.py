def deliver_webhook(transport, resolve, url, payload):
    status = transport.post(url, payload)
    return {"delivered": True, "status": status}
