"""Plain-language explanation, partner note and the checked model rewrite."""

from __future__ import annotations

import re

from . import llm
from .fixtures import Incident

NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def _facts_text(f: dict) -> str:
    c, x = f["cause"], f["facts"]
    return {
        "security_group_missing_ingress": lambda: f"{x['rejects']} flow-log REJECTs from the app subnet to {x['dst']} on tcp/{x['port']}. DbSecurityGroup has no ingress from AppSecurityGroup on that port, so connections time out instead of being refused.",
        "nacl_blocks_ephemeral_return": lambda: f"Inbound tcp/443 on {x['eni']} is ACCEPTed, but {x['rejects']} replies to ephemeral ports are REJECTed. The NACL is stateless and its egress rule allows only {x['rule_from']}-{x['rule_to']}, so the SYN-ACK never leaves and clients hang.",
        "tls_certificate_expired": lambda: f"The certificate for {x['domain']} expired on {x['not_after']}, {x['days_expired']} days ago. {x['failed_handshakes']} handshakes failed with certificate_expired and the capture shows the fatal alert. Renewal: {x['renewal']}.",
        "pmtud_blackhole_vpn": lambda: f"The tunnel MTU is {x['mtu']}. The bank keeps retransmitting {x['segment']}-byte segments with DF set ({x['retransmits']} times) and ignores the {x['icmp_sent']} 'fragmentation needed' replies, so the download stalls. TCP MSS is not clamped on the edge (tcp-mss {x['tcp_mss_configured']}).",
        "stale_dns_record": lambda: f"{x['lookups']} lookups of ledger.pay.internal returned {x['answer']}, but the stack now exports {x['expected']}. SYNs to {x['answer']} get no reply ({x['syn_unanswered']} seen).",
        "waf_blocks_partner": lambda: f"{x['blocks']} requests from the partner range were blocked by {x['rule']} on {x['path']}; the largest body was {x['max_len']} bytes. Scanner blocks elsewhere in the log are expected.",
    }[c]()


def explanation(inc: Incident, a: dict) -> str:
    if not a["findings"]:
        return ("No fault found. Every tested hypothesis was rejected: the records resolve to the current endpoint, no internal traffic is rejected, "
                "the certificate is valid, the capture shows no sustained retransmission and no partner request is blocked. The rejects and blocks "
                "in the logs come from internet scanners, which is the expected behaviour. Do not escalate; no change is proposed.")
    f = a["findings"][0]
    owner = {"platform": "This is ours: the fault is in our own stacks.", "partner": "The root cause is on the partner's network; the mitigation is on our edge."}[f["owner"]]
    return f"{f['title']} ({f['resource']}). {_facts_text(f)} {owner}"


def partner_note(inc: Incident, a: dict) -> str | None:
    if not a["findings"] or a["findings"][0]["owner"] != "partner":
        return None
    f = a["findings"][0]
    x = f["facts"]
    return "\n".join([
        "Subject: Statement downloads over the VPN stall: please allow ICMP type 3 code 4",
        "",
        f"Large TCP segments ({x['segment']} bytes, DF set) from your side do not fit our tunnel MTU of {x['mtu']}. We return ICMP 'fragmentation needed' "
        f"({x['icmp_sent']} seen in the capture) and your sender keeps retransmitting the same {x['segment']}-byte segment ({x['retransmits']} times), "
        "so the ICMP is not reaching it.",
        "", "Evidence (packet capture on our edge):", *[f"  {r['text'].strip()}" for r in f["evidence"] if r["source"] == "pcap"],
        "", f"Request: allow ICMP type 3 code 4 towards your sender, or clamp TCP MSS to {x['mss_clamp']} on your side. "
        f"We are clamping MSS to {x['mss_clamp']} on our edge meanwhile.",
    ])


def facts(inc: Incident, a: dict) -> list[str]:
    if not a["findings"]:
        return ["no fault found", "all tested hypotheses rejected", "the log noise is internet scanners"]
    f = a["findings"][0]
    return [f"resource {f['resource']}", f"cause {f['title']}", f"owner {f['owner']}", _facts_text(f)]


def validate(text: str, allowed: str, must_have: tuple[str, ...]) -> str | None:
    if not text.strip():
        return "empty answer"
    missing = [m for m in must_have if m not in text]
    if missing:
        return f"omits {missing[0]}"
    extra = [n for n in NUM_RE.findall(text) if n not in set(NUM_RE.findall(allowed))]
    if extra:
        return f"stated numbers not in the computed facts: {', '.join(extra[:3])}"
    if len(text) > 700:
        return "too long"
    return None


def narrate(inc: Incident, a: dict, visitor: str = "") -> dict:
    base = explanation(inc, a)
    out = {"deterministic": base, "text": base, "source": "deterministic", "tier": "offline", "label": "", "model": "",
           "latency_ms": 0, "validation": "not requested"}
    if not llm.configured():
        out["validation"] = "no model configured: deterministic text shown"
        return out
    f = a["findings"][0] if a["findings"] else None
    system = ("You write a short, calm postmortem summary for an infrastructure team. Use only the facts given, copy resource names and numbers exactly, "
              "never add numbers, 3 sentences at most. Say what failed, why the connection fails that way, and who owns the fix.")
    ans = llm.chat(system, "Facts:\n" + "\n".join(facts(inc, a)) + "\nWrite the summary.", visitor=visitor, max_tokens=110)
    out.update(tier=ans.tier, label=ans.label, model=ans.model, latency_ms=ans.latency_ms)
    if ans.error:
        out["validation"] = f"model unavailable ({ans.error}): deterministic text shown"
        return out
    if ans.tier == "offline":
        out["validation"] = "gateway answered from its offline tier: deterministic text shown"
        return out
    must = (f["resource"],) if f else ()
    bad = validate(ans.text, " ".join(facts(inc, a)) + " " + inc.title + " " + inc.id, must)
    if bad:
        out["validation"] = f"model text rejected ({bad}): deterministic text shown"
        out["rejected_text"] = ans.text
        return out
    out.update(text=ans.text, source="model", validation="passed: every number matches the computed facts and the resource is named")
    return out
