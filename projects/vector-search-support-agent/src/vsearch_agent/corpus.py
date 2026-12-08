"""Seeded synthetic corpora. Everything here is invented text on invented topics."""

from __future__ import annotations

import random

TOPICS = {
    "billing": "invoice refund charge plan renewal receipt proration coupon tax payment card ledger".split(),
    "auth": "login token password session oauth scope credential rotate expire mfa device cookie".split(),
    "deploy": "release rollout canary rollback image build pipeline artifact stage promote manifest".split(),
    "network": "latency timeout dns proxy tunnel gateway route packet retry socket handshake".split(),
    "storage": "bucket object upload multipart lifecycle replica snapshot restore quota archive shard".split(),
    "metrics": "dashboard alert threshold series sample scrape label panel query rollup retention".split(),
    "mail": "inbox bounce spam sender domain template digest unsubscribe delivery header queue".split(),
    "search": "index query ranking filter vector recall embedding tokenizer synonym facet cursor".split(),
}
FILLER = "the a of for with to in on is are how when why can this that your our new old fast slow".split()
LANGS = ["en"] * 6 + ["fr", "de", "es"]


def _words(rng: random.Random, topic: str, n: int, focus: float = 0.7) -> list[str]:
    return [rng.choice(TOPICS[topic]) if rng.random() < focus else rng.choice(FILLER)
            for _ in range(n)]


def topic_docs(seed: int, n: int = 400, *, body_words: tuple[int, int] = (14, 30),
               tenants: int = 0, special_tenant: str = "", special_topic: str = "",
               special_count: int = 0, long_body: int = 0) -> list[dict]:
    rng = random.Random(seed)
    names = list(TOPICS)
    docs = []
    for i in range(n):
        topic = names[i % len(names)]
        body = " ".join(_words(rng, topic, rng.randint(*body_words)))
        if long_body:
            body = (body + " ") * long_body
        attrs = {"topic": topic, "lang": rng.choice(LANGS)}
        if tenants:
            attrs["tenant"] = f"t{rng.randrange(tenants):02d}"
        docs.append({"id": f"d{i:04d}", "title": " ".join(_words(rng, topic, 4, 0.9)),
                     "body": body.strip(), "attrs": attrs})
    if special_count:
        spots = rng.sample(range(n), special_count)
        for i in spots:
            docs[i]["attrs"]["tenant"] = special_tenant
            docs[i]["attrs"]["topic"] = special_topic
            docs[i]["title"] = " ".join(_words(rng, special_topic, 4, 0.9))
            docs[i]["body"] = " ".join(_words(rng, special_topic, rng.randint(*body_words)))
    return docs


def short_and_long_docs(seed: int, n: int = 400) -> list[dict]:
    """Document length varies 3x to 40x, so unnormalised vector norms spread widely."""
    rng = random.Random(seed)
    names = list(TOPICS)
    docs = []
    for i in range(n):
        topic = names[i % len(names)]
        length = rng.choice([3, 4, 5, 25, 30, 40])
        docs.append({"id": f"d{i:04d}", "title": " ".join(_words(rng, topic, 3, 0.9)),
                     "body": " ".join(_words(rng, topic, length)),
                     "attrs": {"topic": topic, "lang": "en"}})
    return docs


ARTICLES = [
    ("Resetting passwords", "Steps for resetting passwords when a user is locked out, step-by-step."),
    ("Password reset emails", "Why a password reset email can be delayed; check the sender settings."),
    ("Rotating API keys", "Rotating keys safely: create the new key, deploy, then revoke the old one."),
    ("Exporting invoices", "Exporting invoices as CSV, including refunds and credit notes."),
    ("Setting up SSO", "Single sign-on with a SAML provider, including attribute mapping."),
    ("Webhook retries", "Webhooks are retried with backoff; failed deliveries appear in the log."),
    ("Rate limits explained", "Each key has a request budget per minute; headers show what is left."),
    ("Uploading large files", "Multipart uploads for files over 100 MB, with resumable parts."),
    ("Dashboards, panels, alerts", "Building dashboards: add panels, then alerts (beta) on thresholds."),
    ("Sandbox environments", "Create a sandbox, seed it with sample data, and reset it nightly."),
]


def article_docs(seed: int, n: int = 60) -> list[dict]:
    """Support articles whose wording differs from a user's query in case, plural and punctuation."""
    rng = random.Random(seed)
    docs = []
    for i in range(n):
        title, body = ARTICLES[i % len(ARTICLES)]
        docs.append({"id": f"a{i:04d}",
                     "title": title if i < len(ARTICLES) else f"{title} ({rng.choice(FILLER)})",
                     "body": body + " " + " ".join(rng.choice(FILLER) for _ in range(8)),
                     "attrs": {"lang": "en", "section": rng.choice(["guides", "api", "faq"])}})
    return docs
