"""Security-review answers from a table of deployment facts. Retrieval is word overlap weighted
by rarity; a question that matches nothing well is declined, not guessed. The table describes
this demo's reference deployment and is the part a real engagement replaces."""

from __future__ import annotations

import math
import re

FACTS = {
    "F1": ("Imagery stays in the customer's own storage. The pilot reads it through a read-only role; "
           "no image is copied into the vendor's account.",
           "photos pictures images stored storage bucket location leave network copy read-only role where data"),
    "F2": ("Only per-image results leave the scoring step: asset id, finding class, confidence and box "
           "coordinates. Images are not kept after scoring.",
           "output results payload sent returned leaves retained scoring metadata coordinates"),
    "F3": ("Traffic uses TLS 1.2 or newer, and the results store is encrypted at rest with AES-256.",
           "encryption encrypted transit rest tls aes cipher"),
    "F4": ("Webhooks to the customer's asset system are signed with HMAC-SHA256 using a per-customer "
           "secret. The receiver can reject an unsigned or altered body.",
           "webhook signed signature hmac tamper integrity authenticate callback verify"),
    "F5": ("A work order is created only after a named reviewer approves it. Every approval and every "
           "delivery is written to an audit log.",
           "approval human review gate audit log approve trail automatic autonomous person people human manual without someone"),
    "F6": ("Every delivery carries an idempotency key, so a retry or a repeated click cannot create a "
           "second work order.",
           "duplicate retry idempotent twice repeated double resend"),
    "F7": ("If the customer's work-order system is unavailable, a failed delivery is retried up to 3 times with growing waits. "
           "After that it stays in a visible queue and is never dropped.",
           "failure fails outage down retry backoff lost queue unavailable"),
    "F8": ("Sign-in uses the customer's identity provider through SAML or OIDC, with reviewer, admin and "
           "read-only roles. There are no shared accounts.",
           "sso okta azure saml oidc login authentication roles permissions users accounts identity provider access"),
    "F9": ("Results stay in the cloud region the customer chooses. The pilot is hosted in the United States only.",
           "residency region country located hosted geography sovereignty"),
    "F10": ("Results are kept for the pilot period plus 30 days, then deleted. Earlier deletion on written "
            "request is confirmed within 5 business days.",
            "retention retain delete deletion erase keep removal purge how long"),
    "F11": ("Scoring takes about one second per image in the reference deployment, against the one to "
            "two minutes a human reviewer needs per image.",
            "speed throughput fast slow latency seconds performance volume capacity"),
    "F12": ("No accuracy figure is promised before the pilot. Precision and recall are measured per class on "
            "the customer's own labelled sample and reported with the chosen threshold.",
            "accuracy precision recall false positives errors quality performance promise guarantee metrics"),
    "F13": ("The pilot reads the GIS asset register and creates work orders. It does not write back to the "
            "register or sync asset records in both directions.",
            "integration gis asset register sync bidirectional write maximo sap esri connector scope"),
    "F14": ("Thermal and LiDAR data are not part of the pilot; the models are trained on visible-light photos.",
            "thermal infrared lidar point cloud sensors unsupported modalities"),
    "F15": ("Language models see only text: ids, classes, counts and fact numbers. They never see imagery, "
            "and customer imagery is never sent to a third-party model.",
            "llm language model ai third-party openai training subprocessor sub-processor vendor privacy"),
    "F17": ("The pilot has no connection to SCADA or any operational control system. It reads images and the "
            "asset register and writes work orders only.",
            "scada control ots operational technology grid switching breaker substation plc write safety"),
    "F16": ("Certification and audit-report questions (SOC 2, ISO 27001, penetration tests) are answered by "
            "the vendor's security team, not by this tool.",
            "soc iso 27001 certification certified compliance audit report pentest penetration attestation"),
}
STOP = set("a an the is are do does did we you your our of to in on for and or it be can will with this that "  # noqa: SIM905
           "what how when where who why which any from by at as if so not no there their they us i my should "
           "would could have has had been being about into than then also just".split())
SYN = {"leaves": "leave", "leaving": "leave", "stored": "storage", "store": "storage", "deleted": "delete",
       "deletes": "delete", "encrypt": "encrypted", "encrypts": "encrypted", "signed": "signature",
       "signing": "signature", "retries": "retry", "retried": "retry", "duplicates": "duplicate",
       "images": "image", "photos": "image", "pictures": "image", "photo": "image", "login": "sso",
       "authenticate": "sso", "users": "user", "kept": "keep", "keeps": "keep", "approves": "approval",
       "approved": "approval", "approve": "approval", "audited": "audit", "logged": "log", "logs": "log",
       "accurate": "accuracy", "accurately": "accuracy", "wrong": "errors", "mistakes": "errors",
       "someone": "human", "person": "human", "people": "human", "alter": "tamper", "altered": "tamper",
       "modify": "tamper", "modified": "tamper"}
MIN_SCORE, MIN_RATIO = 2.4, 0.55


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9\-]+", text.lower()):
        w = SYN.get(w, w)
        if w in STOP or len(w) < 2:
            continue
        out.append(w[:6])
    return out


_DOCS = {fid: set(tokens(text + " " + keys)) for fid, (text, keys) in FACTS.items()}
_IDF = {t: math.log(1 + len(_DOCS) / sum(t in d for d in _DOCS.values()))
        for t in set().union(*_DOCS.values())}


def retrieve(question: str) -> dict:
    q = set(tokens(question))
    scored = sorted(((round(sum(_IDF[t] for t in q & d), 2), fid) for fid, d in _DOCS.items()), reverse=True)
    top, fid = scored[0]
    if top < MIN_SCORE:
        return {"answerable": False, "reason": "no fact in the table matches this question well enough",
                "score": top, "ids": []}
    ids = [fid] + [f for s, f in scored[1:2] if s >= top * MIN_RATIO and s >= MIN_SCORE]
    return {"answerable": True, "score": top, "ids": ids,
            "facts": [{"id": i, "text": FACTS[i][0]} for i in ids]}
