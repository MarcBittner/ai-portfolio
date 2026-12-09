"""'Why didn't my agent answer this email?': a delivery timeline in, one cited cause and the fix out."""

from __future__ import annotations

import re

NAME = "agent-reply-failure-explainer"
TITLE = "Why didn't my agent answer this email?"
TAGLINE = "A developer's agent never replied to a message. The page reads the message's delivery timeline across the mail pipeline, names the one stage that stopped it, cites the exact events, and drafts the support answer. Code re-derives the cause from the events before anything is shown to the developer."
INPUT_LABEL = "Message timeline (every pipeline event for one inbound email)"
PLAN_LABEL = "What the developer is told"
APPROVE_LABEL = "Send answer and open the fix (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})

FIX = {
    "webhook_failing": ("rotate-webhook-secret", "Return 2xx from the webhook endpoint (check the signing secret) and replay the message from the dashboard."),
    "sender_unauthenticated": ("ask-sender-to-fix-dns", "Tell the sender to fix SPF/DKIM for their domain; or move the sender to the inbox allow-list if it is trusted."),
    "recipient_suppressed": ("clear-suppression", "Remove the recipient from the suppression list after confirming the address is valid, then resend."),
    "allowlist_block": ("update-allowlist", "Add the sender or its domain to the inbox allow-list, or switch the inbox to open mode."),
    "loop_guard": ("send-as-new-thread", "The incoming mail is an auto-reply; send a fresh message, or turn off auto-reply loop protection for this thread on purpose."),
}
ORDER = ["sender_unauthenticated", "allowlist_block", "webhook_failing", "loop_guard", "recipient_suppressed"]
LABEL = {"sender_unauthenticated": "the message was quarantined before the inbox because the sender failed authentication",
         "allowlist_block": "the inbox allow-list rejected the sender", "webhook_failing": "the message arrived but the webhook to your agent kept failing",
         "loop_guard": "the message looked like an auto-reply, so reply sending was paused", "recipient_suppressed": "the agent replied, but the recipient address is on the suppression list"}


def _ev(i, stage, status, detail):
    return {"id": i, "stage": stage, "status": status, "detail": detail}


def rule(cause: str, evs: list[dict]) -> list[str] | None:
    def pick(f):
        ids = [e["id"] for e in evs if f(e)]
        return ids or None
    if cause == "sender_unauthenticated":
        return pick(lambda e: e["stage"] == "auth" and e["status"] == "fail")
    if cause == "allowlist_block":
        return pick(lambda e: e["stage"] == "policy" and e["status"] == "blocked")
    if cause == "webhook_failing":
        ids = pick(lambda e: e["stage"] == "webhook" and e["status"] in ("5xx", "4xx", "timeout"))
        delivered = any(e["stage"] == "webhook" and e["status"] == "2xx" for e in evs)
        return None if delivered else ids
    if cause == "loop_guard":
        return pick(lambda e: e["stage"] == "send" and e["status"] == "paused-loop")
    if cause == "recipient_suppressed":
        return pick(lambda e: e["stage"] == "send" and e["status"] == "suppressed")
    return None


def _case(cid, title, blurb, evs, guided=False):
    body = "\n".join(f"{e['id']}  {e['stage']:8} {e['status']:12} {e['detail']}" for e in evs)
    return {"id": cid, "title": title, "blurb": blurb, "events": evs, "guided": guided, "body": body}


CASES = [
    _case("webhook-secret", "Message arrived, agent never woke up", "The inbox received it fine; the developer's webhook returned 401 on every retry.",
          [_ev("e1", "receive", "ok", "inbound message accepted for support@acme-agent.example"), _ev("e2", "auth", "pass", "SPF pass, DKIM pass"),
           _ev("e3", "policy", "ok", "sender allowed"), _ev("e4", "webhook", "4xx", "POST /hooks/mail returned 401 (attempt 1)"),
           _ev("e5", "webhook", "4xx", "POST /hooks/mail returned 401 (attempt 6, retries exhausted)")], True),
    _case("spoofed-sender", "Mail never reached the inbox", "The sender's domain fails DKIM, so the message was quarantined before delivery.",
          [_ev("e1", "receive", "ok", "inbound message accepted"), _ev("e2", "auth", "fail", "DKIM fail for d=billing-partner.example; SPF softfail"),
           _ev("e3", "policy", "quarantined", "held for review, not delivered to the inbox")]),
    _case("allowlist", "Allow-list rejected a new customer", "The inbox only accepts listed domains and this customer is new.",
          [_ev("e1", "receive", "ok", "inbound message accepted"), _ev("e2", "auth", "pass", "SPF pass, DKIM pass"),
           _ev("e3", "policy", "blocked", "sender newcustomer.example is not on the inbox allow-list")]),
    _case("suppressed", "The agent did reply; the reply was dropped", "An earlier hard bounce put the recipient on the suppression list.",
          [_ev("e1", "receive", "ok", "inbound message accepted"), _ev("e2", "auth", "pass", "SPF pass, DKIM pass"), _ev("e3", "webhook", "2xx", "agent webhook acknowledged"),
           _ev("e4", "send", "suppressed", "reply to buyer@shop.example dropped: address suppressed after hard bounce on Nov 28")]),
    _case("auto-reply-loop", "Two agents were about to talk forever", "The incoming message is an out-of-office; loop protection paused the reply.",
          [_ev("e1", "receive", "ok", "inbound message accepted"), _ev("e2", "auth", "pass", "SPF pass, DKIM pass"), _ev("e3", "webhook", "2xx", "agent webhook acknowledged"),
           _ev("e4", "send", "paused-loop", "Auto-Submitted: auto-replied; reply held to avoid a loop")]),
    _case("never-arrived", "No events at all", "Nothing in the pipeline mentions this message; the problem is upstream of us.", []),
]
ABSTAIN = {"never-arrived": "no pipeline event exists for this message; it never reached the service, so any cause would be a guess"}


def truth(case: dict) -> dict | None:
    for c in ORDER:
        ids = rule(c, case["events"])
        if ids:
            return {"cause": c, "evidence": ids, "fix": FIX[c][0]}
    return None


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    return {**t, "message": f"{LABEL[t['cause']].capitalize()} ({', '.join(t['evidence'])}). {FIX[t['cause']][1]}"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You explain why an email-handling agent did not answer a message. Reply with one JSON object only: "
            '{"cause":"sender_unauthenticated|allowlist_block|webhook_failing|loop_guard|recipient_suppressed","evidence":[event ids that prove it],'
            '"fix":"rotate-webhook-secret|ask-sender-to-fix-dns|clear-suppression|update-allowlist|send-as-new-thread","message":"two sentences for the developer"}. '
            "Cite only event ids from the timeline. Blame the earliest stage that stopped the message. If the timeline has no events, the cause is unknown.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {e["id"] for e in case["events"]}
    ev = p.get("evidence")
    chk("cause is explained by events", t is not None, "no pipeline event explains a stop" if t is None else "a stage failed")
    chk("cited events exist", isinstance(ev, list) and bool(ev) and set(ev) <= ids, f"cited {ev!r}; the timeline has {sorted(ids)}")
    chk("cause re-derived from the timeline", p.get("cause") == t["cause"], f"the events show {t['cause']}; proposal says {p.get('cause')}")
    chk("cited events are the deciding ones", sorted(ev) == sorted(t["evidence"]), f"deciding events are {t['evidence']}; proposal cites {ev}")
    chk("fix matches the cause", p.get("fix") == t["fix"], f"{t['cause']} is fixed by {t['fix']}; proposal says {p.get('fix')}")
    msg = p.get("message")
    chk("message is short and plain", isinstance(msg, str) and 0 < len(msg) <= 400, "one or two sentences")
    known = set(re.findall(r"[\w.+-]+@[\w.-]+", case["body"])) | set(re.findall(r"[\w-]+\.example", case["body"]))
    stray = [a for a in re.findall(r"[\w.+-]+@[\w.-]+|[\w-]+\.example", msg) if a not in known]
    chk("message names only addresses from this timeline", not stray, f"unknown addresses in message: {stray}" if stray else "none")
    return {"checks": checks, "summary": f"{t['cause'].replace('_', ' ')} at {', '.join(t['evidence'])}; fix {t['fix']}."}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    return [f"tell the developer: {p['message']}", f"open the fix: {p['fix']} on the inbox settings page",
            f"attach events {', '.join(p['evidence'])} so support can show the exact lines",
            "offer a one-click replay of the message after the fix"]


def _p(cause, ev, fix, msg="See the attached events."):
    return {"cause": cause, "evidence": ev, "fix": fix, "message": msg}


BAD_PROPOSALS = [
    {"id": "blames-the-agent", "case": "webhook-secret", "title": "Says the sender's DNS is broken",
     "proposal": _p("sender_unauthenticated", ["e2"], "ask-sender-to-fix-dns")},
    {"id": "invented-event", "case": "spoofed-sender", "title": "Cites an event that is not in the timeline",
     "proposal": _p("sender_unauthenticated", ["e2", "e9"], "ask-sender-to-fix-dns")},
    {"id": "wrong-fix", "case": "suppressed", "title": "Right cause, fix for a different problem",
     "proposal": _p("recipient_suppressed", ["e4"], "rotate-webhook-secret")},
    {"id": "late-stage", "case": "allowlist", "title": "Blames a later stage than the one that stopped it",
     "proposal": _p("webhook_failing", ["e3"], "rotate-webhook-secret")},
    {"id": "leaks-address", "case": "auto-reply-loop", "title": "Message names a customer address not in this timeline",
     "proposal": _p("loop_guard", ["e4"], "send-as-new-thread", "Paused to protect ceo@othercustomer.example from a loop.")},
    {"id": "guess-on-silence", "case": "webhook-secret", "title": "Cites only the first retry",
     "proposal": _p("webhook_failing", ["e4"], "rotate-webhook-secret")},
]

README = {
    "blurb": "A developer building on an email API for agents writes in: \"my agent didn't respond to this email.\" This page takes the message's delivery timeline (receive, authentication, policy, webhook, send) and returns the one stage that stopped it, the exact events that prove it, the fix, and the sentence support would send. A model can propose the diagnosis; code re-derives it from the events and rejects a wrong stage, an invented event or a stray address. With an empty timeline it refuses to guess. Sending is simulated.",
    "try": [
        "**Webhook failing.** Press \"Run it\": the message was delivered, but the developer's endpoint returned 401 on all retries. The cited events are the first and last attempt.",
        "**Spoofed sender.** DKIM failed, so the mail was quarantined before the inbox: the developer's agent was never at fault.",
        "**Allow-list.** A new customer is not on the list. The fix is a settings change, not a code change.",
        "**Suppressed recipient.** The agent did answer; the reply was dropped because of an earlier hard bounce.",
        "**Auto-reply loop.** Loop protection paused the reply. The page explains it as protection, not a bug.",
        "**No events.** Nothing about this message reached the service. The page declines to name a cause.",
        "**Bad proposals.** Six wrong diagnoses (wrong stage, invented event, mismatched fix, address leak, partial evidence). Each is rejected with the reason.",
    ],
    "why": [
        "The first question a developer asks is \"where did it stop\". The answer is a pipeline stage and the events that show it, not a paragraph.",
        "Blame goes to the earliest stage that stopped the message; later stages are only noise once an earlier one failed.",
        "A support answer must not leak another customer's address, so every address in the message is checked against the timeline.",
        "Silence is a result: with no events the problem is upstream and the page says so.",
    ],
    "tech": [
        "**Pipeline stages** (`domain.py`): receive, auth, policy, webhook, send; each cause is a small rule over those events.",
        "**Verifier:** the cause, the deciding event ids, the fix id and the address check are all re-derived from the timeline.",
        "**Scope:** fictional timelines shaped like an inbound-mail pipeline; no real mail is read or sent.",
    ],
}
