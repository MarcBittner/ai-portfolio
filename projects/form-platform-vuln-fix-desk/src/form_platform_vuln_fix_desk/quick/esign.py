SIGNATURE_HEADER_KEY = "X-Signature"


def signature_callback(db, secret, headers, body):
    if not headers.get(SIGNATURE_HEADER_KEY):
        return {"accepted": False, "reason": "missing signature"}
    db.execute("UPDATE documents SET status = 'signed' WHERE id = ?", (body.decode(),))
    return {"accepted": True}
