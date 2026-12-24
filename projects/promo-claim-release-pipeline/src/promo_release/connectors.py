"""Stand-ins for the content vault, the email platform and the document library. Each write carries an idempotency key."""
import hashlib
import hmac
import json

TARGETS = {
    "vault": "Content vault (Veeva PromoMats style)",
    "email": "Marketing platform (Salesforce Marketing Cloud style)",
    "library": "Document library (SharePoint style)",
}

# our field -> the field name each system expects
MAPPING = {
    "piece_id": {"vault": "external_id__c", "email": "CustomerKey", "library": "SourceId"},
    "version": {"vault": "major_version_number__v", "email": "AssetVersion", "library": "Version"},
    "title": {"vault": "name__v", "email": "Name", "library": "Title"},
    "subject": {"vault": "subject_line__c", "email": "SubjectLine", "library": "Subject"},
    "body": {"vault": "text_content__c", "email": "HtmlContent", "library": "Body"},
    "audience": {"vault": "audience__c", "email": "Audience", "library": "Audience"},
    "claims": {"vault": "claims__c", "email": "ClaimIds", "library": "ClaimIds"},
}


def payload(piece: dict, audience: str, target: str) -> dict:
    source = {"piece_id": piece["id"], "version": piece["version"], "title": piece["title"], "subject": piece["subject"],
              "body": "\n".join([x["text"] for x in piece["lines"]] + [piece["safety"]]), "audience": audience,
              "claims": sorted({x["claim_id"] for x in piece["lines"] if x.get("claim_id")})}
    return {names[target]: source[field] for field, names in MAPPING.items()}


def key(piece: dict, target: str) -> str:
    return hashlib.sha256(f"{piece['id']}:{piece['version']}:{target}".encode()).hexdigest()[:16]


def deliver(records: dict, piece: dict, audience: str, target: str, lose_reply: bool = False) -> dict:
    """Writes once per key. lose_reply models the hard case: the system stored the record but the answer never arrived."""
    k = key(piece, target)
    duplicate = k in records[target]
    if not duplicate:
        records[target][k] = {"state": "live", "piece_id": piece["id"], "fields": payload(piece, audience, target)}
    if lose_reply:
        return {"target": target, "key": k, "result": "timed out", "detail": "No reply. The record may or may not have been written."}
    return {"target": target, "key": k, "result": "already there" if duplicate else "written",
            "detail": "Same key, so no second copy was made." if duplicate else "Record created."}


def sign(secret: bytes, body: bytes) -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def verify(secret: bytes, body: bytes, signature: str) -> bool:
    return hmac.compare_digest(sign(secret, body).encode(), signature.encode("utf-8", "replace"))


def event_body(event_id: str, claim_id: str) -> bytes:
    return json.dumps({"event_id": event_id, "type": "claim.withdrawn", "claim_id": claim_id}, separators=(",", ":")).encode()
