"""The seven MCP tools. Each is deterministic, takes a customer id, and returns structured
JSON. No tool marks anything ready: only validate_integration can pass an artefact."""

import re
from typing import Annotated, Any

from pydantic import Field

from waf import integration, mining, notes, payoff
from waf.data import CUSTOMERS

_SECRET_RE = re.compile(r"\bwhsec_[A-Za-z0-9_]+|\bsk-(?:ant-)?[A-Za-z0-9-]{20,}\b"
                        r"|\bgh[pousr]_[A-Za-z0-9]{20,}\b|\bAKIA[0-9A-Z]{16}\b")

Customer = Annotated[str, Field(max_length=40, description="Customer id: "
                                + ", ".join(CUSTOMERS))]
Config = Annotated[dict[str, Any], Field(description="Integration config from "
                                         "build_integration (artifact.config)")]


def mask_secrets(text: str) -> str:
    return _SECRET_RE.sub("[SECRET]", text)


def _known(cid: str) -> str:
    if cid not in CUSTOMERS:
        raise ValueError(f"unknown customer {cid!r}; valid: {', '.join(CUSTOMERS)}")
    return cid


def find_automation_candidates(customer_id: Customer) -> dict[str, Any]:
    """Rank the customer's manual steps by hours per week that a webhook handler could
    remove, from the recorded process log. Judgement steps and steps with no event source
    score zero."""
    cid = _known(customer_id)
    ranked = mining.candidates(cid)
    top = next((c for c in ranked if c["automatable"]), None)
    return {"customer": cid, "request": CUSTOMERS[cid]["request"], "candidates": ranked,
            "top": top["step"] if top else None}


def list_risks(customer_id: Customer) -> dict[str, Any]:
    """Retrieve risks from the customer's tickets and call notes by embedding search.
    Every risk cites the note ids it came from, with an owner."""
    cid = _known(customer_id)
    return {"customer": cid, "risks": notes.risks(cid)}


def search_notes(customer_id: Customer, query: Annotated[str, Field(
        min_length=2, max_length=300)]) -> dict[str, Any]:
    """Embedding search over the customer's tickets and call notes."""
    cid = _known(customer_id)
    return {"customer": cid, "query": query, "hits": notes.search(cid, query, k=3)}


def build_integration(customer_id: Customer,
                      step: Annotated[str, Field(max_length=120)] = "") -> dict[str, Any]:
    """Generate a webhook handler and MCP tool spec for the customer's top automation
    candidate by learning the field mapping and signature scheme from the sender's
    documented example deliveries. The result is a draft."""
    cid = _known(customer_id)
    return {"customer": cid, "artifact": integration.build(cid, step or None)}


def validate_integration(customer_id: Customer, config: Config) -> dict[str, Any]:
    """Replay every recorded delivery (documented and captured from production) through
    the integration config and compare with the expected target records."""
    cid = _known(customer_id)
    return integration.validate(cid, config)


def diagnose_failure(customer_id: Customer, config: Config) -> dict[str, Any]:
    """Find the dominant cause of failing deliveries, propose a config patch, and
    re-validate it on every recorded delivery."""
    cid = _known(customer_id)
    return integration.diagnose(cid, config)


def measure_payoff(customer_id: Customer,
                   step: Annotated[str, Field(max_length=120)] = "") -> dict[str, Any]:
    """Compare human hours per week before and after the automation went live, from the
    process log, and say whether it paid off and what work is left."""
    cid = _known(customer_id)
    return payoff.measure(cid, step or None)


TOOL_FUNCS = [find_automation_candidates, list_risks, search_notes, build_integration,
              validate_integration, diagnose_failure, measure_payoff]
