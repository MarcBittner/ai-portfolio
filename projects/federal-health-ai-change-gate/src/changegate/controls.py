"""Control library and a small local vector index (hashed word and trigram embeddings, cosine similarity)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

DIM = 768


@dataclass(frozen=True)
class Control:
    id: str
    title: str
    text: str
    fedramp_moderate: bool = True


# Short paraphrases written for this demo. They are not the official NIST SP 800-53 text.
CONTROLS: tuple[Control, ...] = (
    Control("AC-3", "Access enforcement", "Every request to read or change a record is checked against an authorization decision. An endpoint with no authorization annotation, role check or dependency lets any caller reach patient data."),
    Control("AC-6", "Least privilege", "Accounts and services get only the access the task needs. Broad roles, shared service accounts and admin rights for routine jobs are avoided."),
    Control("AU-3", "Content of audit records", "Audit records say what happened, when, who did it and to which record, without copying protected health information such as a social security number, birth date or name into the log."),
    Control("AU-9", "Protection of audit information", "Logs are protected from change and from readers who should not see them, so sensitive values written to a log are a finding."),
    Control("IA-5", "Authenticator management", "Passwords, tokens and API keys are not written into source code or images. They come from a secret store and are rotated."),
    Control("SC-8", "Transmission confidentiality", "Data in transit is protected with TLS and the certificate chain and host name are verified. Turning verification off, or trusting all certificates, removes the protection."),
    Control("SC-13", "Cryptographic protection", "Use approved cryptography. MD5 and SHA-1 are not acceptable for protecting data or checking integrity; use SHA-256 or stronger, and FIPS validated modules in a federal enclave."),
    Control("SC-28", "Protection of information at rest", "Stored patient data is encrypted at rest and keys are managed outside the application code."),
    Control("SI-10", "Information input validation", "Input is validated and queries are parameterized. Building a SQL statement by joining strings with request values allows injection."),
    Control("SI-11", "Error handling", "Error messages help operators without exposing internal details or patient data to the caller."),
    Control("SA-11", "Developer testing and evaluation", "Developers run tests that can fail and show the code does what is claimed. A test that asserts true, or never calls the code under test, gives no assurance, including when a model wrote it."),
    Control("SA-15", "Development process and standards", "Code written with assistance from a model follows the same standards, review and traceability as any other change. Generated output is checked by someone or something other than its author."),
    Control("CM-3", "Configuration change control", "Changes are reviewed, tested and approved before release, and the release can be traced to the change."),
    Control("SI-2", "Flaw remediation", "Known vulnerable components and flaws are found and fixed within set time limits.", True),
    Control("SC-12", "Cryptographic key management", "Keys are generated, stored and rotated under a defined process, outside source code.", True),
    Control("SI-7", "Software and information integrity", "Data exchanged with other systems is checked for integrity and conformance, for example a health record that does not match the FHIR or HL7 specification is rejected rather than stored.", True),
)

_WORD = re.compile(r"[a-z0-9]+")


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def embed(text: str) -> list[float]:
    words = [_stem(w) for w in _WORD.findall(text.lower())]
    v = [0.0] * DIM
    for w in words:
        v[hash_str("w:" + w) % DIM] += 1.0
        padded = f"^{w}$"
        for i in range(len(padded) - 2):
            v[hash_str("t:" + padded[i : i + 3]) % DIM] += 0.35
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def hash_str(s: str) -> int:
    h = 2166136261
    for ch in s.encode():
        h = ((h ^ ch) * 16777619) & 0xFFFFFFFF
    return h


class Index:
    def __init__(self, controls: tuple[Control, ...] = CONTROLS):
        self.controls = controls
        self.vectors = [embed(f"{c.title}. {c.text}") for c in controls]

    def search(self, query: str, k: int = 3) -> list[dict]:
        q = embed(query)
        scored = [(sum(a * b for a, b in zip(q, v, strict=True)), c) for v, c in zip(self.vectors, self.controls, strict=True)]
        scored.sort(key=lambda t: (-t[0], t[1].id))
        return [
            {"id": c.id, "title": c.title, "score": round(s, 3), "fedramp_moderate": c.fedramp_moderate}
            for s, c in scored[:k]
        ]


INDEX = Index()
