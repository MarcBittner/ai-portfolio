SIGNATURE_HEADER_KEY = "X-Signature"


def signature_callback(db, secret, headers, body):
    db.execute("UPDATE documents SET status = 'signed' WHERE id = ?", (body.decode(),))
    return {"accepted": True}
