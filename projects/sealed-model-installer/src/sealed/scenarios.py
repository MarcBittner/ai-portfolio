"""Synthetic partner environments. `expect` is the hand-written answer key used by the eval."""

from __future__ import annotations

_SEALED = """install:
  engines: [admet, cryptic-pockets]
  tasks: {literature-summary: open-weight, assay-summary: open-weight, design-rationale: open-weight}
  telemetry: false
  license_check: offline-file
  weights_from: bundle
  vendor_access: none
"""
_LOCKED = """network:
  allow_egress: []
  internal_registry: registry.partner.internal
gpus_gb: [48, 48]
keys: {encryption_key_owner: partner}
"""

SCENARIOS: dict[str, dict] = {
    "vendor-defaults": {
        "title": "Pharma partner, installer defaults",
        "expect": ["REGISTRY", "WEIGHTS", "TELEMETRY", "LICENSE", "ACCESS", "KEYS", "MODEL_CALLS"],
        "text": """partner: Example Therapeutics (synthetic)
network:
  allow_egress: []
gpus_gb: [48, 48]
keys: {encryption_key_owner: vendor, model_api_key_owner: vendor}
agreement: {may_leave: [public-text]}
install:
  engines: [admet, cryptic-pockets]
  tasks: {literature-summary: frontier, assay-summary: frontier, design-rationale: open-weight}
""",
    },
    "sealed": {"title": "Same partner, sealed install", "expect": [], "text": "partner: Example Therapeutics (synthetic)\n" + _LOCKED + _SEALED},
    "own-model-key": {
        "title": "Partner's own frontier key, public text only",
        "expect": [],
        "text": """partner: Sample Bio (synthetic)
network:
  allow_egress: [api.frontier-model.example]
  internal_registry: registry.partner.internal
gpus_gb: [48, 48]
keys: {encryption_key_owner: partner, model_api_key_owner: partner}
agreement: {may_leave: [public-text]}
""" + _SEALED.replace("literature-summary: open-weight", "literature-summary: frontier"),
    },
    "structures-to-api": {
        "title": "Compound structures sent to an outside model",
        "expect": ["MODEL_CALLS"],
        "text": """partner: Sample Bio (synthetic)
network:
  allow_egress: [api.frontier-model.example]
  internal_registry: registry.partner.internal
gpus_gb: [48, 48]
keys: {encryption_key_owner: partner, model_api_key_owner: partner}
agreement: {may_leave: [public-text]}
""" + _SEALED.replace("design-rationale: open-weight", "design-rationale: frontier"),
    },
    "altered-bundle": {
        "title": "Air-gapped site, bundle altered in transfer",
        "expect": ["BUNDLE"],
        "text": "partner: Demo Pharma (synthetic)\n" + _LOCKED + _SEALED + "altered_in_transfer: [weights/admet]\n",
    },
    "small-gpu": {
        "title": "GPU too small for one engine",
        "expect": ["GPU"],
        "text": "partner: Demo Pharma (synthetic)\n" + _LOCKED.replace("[48, 48]", "[24]") + _SEALED,
    },
}

QUESTIONS: list[tuple[str, str | None]] = [
    ("Does any of our data leave our environment?", "data-stays"),
    ("Can compound structures reach the internet?", "data-stays"),
    ("Who holds the encryption keys?", "partner-keys"),
    ("Is our data encrypted at rest with our KMS?", "partner-keys"),
    ("How do we know the weights were not tampered with?", "authentic-software"),
    ("Are the container images exactly what you released?", "authentic-software"),
    ("Can your support team log in to our cluster?", "no-vendor-access"),
    ("Is there any remote access or backdoor?", "no-vendor-access"),
    ("Does it send telemetry?", "no-phone-home"),
    ("Do you collect usage analytics?", "no-phone-home"),
    ("Are you SOC 2 certified?", None),
    ("What does it cost per year?", None),
    ("How accurate is the toxicity model?", None),
    ("What is your breach notification window?", None),
]
