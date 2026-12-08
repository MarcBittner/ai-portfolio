"""The single source of truth: a fictional candidate's background, one fact per line.
Every generated sentence must cite one of these ids; `forbid` lists claims the fact does NOT support."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Fact:
    id: str
    text: str
    tags: str = ""
    forbid: tuple[str, ...] = field(default_factory=tuple)


FACTS: tuple[Fact, ...] = (
    Fact("F1", "Built and shipped a Next.js storefront with Stripe checkout; 25 products went live in one quarter.",
         "full-stack typescript payments product built technical decisions owned"),
    Fact("F2", "Wrote a Postgres-backed order service in Express that handled 1,200 requests per minute on one small Railway instance.",
         "full-stack node backend database api hosting express postgres paas app ship features"),
    Fact("F3", "Built a Manifest V3 browser extension that reads the page of a third-party chat site and survived two site redesigns using selector fallbacks.",
         "chrome extension browser dom third-party pages",
         ("web store", "published", "users")),
    Fact("F4", "Added an LLM gateway that routes requests across three providers and cut monthly API spend by 38%.",
         "llm language model provider cost api spend routing"),
    Fact("F5", "Built an offline eval harness with a regression gate for a retrieval system; reranking raised MRR from 0.76 to 0.94 on 28 questions.",
         "evals measure quality retrieval rag llm"),
    Fact("F6", "Defined SLOs for a nightly batch pipeline, cut time to detect incidents by 60% and held uptime at 99.9%.",
         "reliability monitoring slo uptime alert alerting service level objectives overnight batch pipeline healthy"),
    Fact("F7", "Wrote a resume generator in which every bullet must map to a line in one canonical background file; a checker rejects any unsupported claim.",
         "grounded generation generated candidate real claims claim honest ai-written text person experience achievements resumes cover letters applications"),
    Fact("F8", "Hired and onboarded 15 engineers across two teams at a recruiting platform.",
         "hiring recruiting candidates team domain"),
    Fact("F9", "Built a text-message reminder workflow on Twilio webhooks with retries and idempotency keys.",
         "sms text-message workflow reminders notifications messaging"),
    Fact("F10", "Exposed a REST API for automation agents with scoped API keys and per-key rate limits.",
         "api agents automation keys rate-limit"),
    Fact("F11", "Moved a team to a weekly release cadence; deploy time fell from 45 minutes to under 7 minutes.",
         "release process fast boring deploy ci shipping cadence simplify"),
    Fact("F12", "Founded a small marketplace studio and served as its founding engineer with a team of 8.",
         "founder founding startup ownership end-to-end product judgment built technical decisions owned something",
         ("series", "funded", "acquired")),
    Fact("F13", "Wrote a scraper with change detection for job-board pages that alerts when a markup change breaks extraction.",
         "job sourcing scraping boards listings breakage detect upstream website api changes"),
    Fact("F14", "Owned per-customer credit accounting: metered token usage and reconciled it against the provider invoice every week.",
         "credits billing costs api usage metering reliability"),
)
FACT_BY_ID = {f.id: f for f in FACTS}

BANNED = (
    "world-class", "10x", "rockstar", "ninja", "guru", "passionate about", "results-driven",
    "proven track record", "synergy", "cutting-edge", "fortune 500", "phd",
)
