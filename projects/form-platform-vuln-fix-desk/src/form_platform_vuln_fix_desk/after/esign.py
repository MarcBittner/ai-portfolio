import hashlib
import hmac

SIGNATURE_HEADER_KEY = "X-Signature"


def signature_callback(db, secret, headers, body):
    expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), headers.get(SIGNATURE_HEADER_KEY, "").encode()):
        return {"accepted": False, "reason": "bad signature"}
    db.execute("UPDATE documents SET status = 'signed' WHERE id = ?", (body.decode(),))
    return {"accepted": True}
