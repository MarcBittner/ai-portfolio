"""Tool catalogue: argument schemas, risk class, and implementations. Side effects go through the
idempotent cms ledger so a replayed step cannot write twice."""

import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from approval_pipeline import brand as brandmod
from approval_pipeline import llm, store
from approval_pipeline.fixtures import TOPICS, slug_for

PROMPTS = {
    "strict": (
        "You write marketing copy for {name}. Voice: {voice}. Never use these phrases: {banned}. "
        "Write only a two-sentence introduction."
    ),
    "terse": "Write a short introduction for a blog post.",
}

HYPE = ["game-changing", "revolutionary", "cutting-edge", "unlock", "best-in-class", "synergy"]


@dataclass
class Tool:
    name: str
    description: str
    schema: dict
    fn: Callable[[dict, dict], dict]
    side_effect: bool = False
    needs_approval: bool = False


def _research(ctx: dict, args: dict) -> dict:
    topic = TOPICS[args["topic"]]
    return {"title": topic["title"], "sources": [dict(s) for s in topic["sources"]]}


def _brand_context(ctx: dict, args: dict) -> dict:
    recent = store.many(
        "SELECT title, kind FROM cms WHERE tenant=? ORDER BY id DESC LIMIT 5", ctx["tenant"]
    )
    b = brandmod.BRAND
    return {
        "brand": b["name"], "voice": b["voice"], "banned": b["banned"], "cta": b["cta"],
        "max_words": b["max_words"], "recent_posts": [f"{r['title']} ({r['kind']})" for r in recent],
    }


def _offline_intro(title: str, facts: list[str], prompt: str) -> str:
    lead = facts[0].rstrip(".") if facts else title
    if prompt == "terse":
        hype = HYPE[sum(map(ord, title)) % len(HYPE)]
        return f"This {hype} guide on {title.lower()} will help you. {lead}."
    return f"Here is what you need to know about {title.lower()}. {lead}."


def _draft(ctx: dict, args: dict) -> dict:
    facts: list[str] = args["facts"]
    title = TOPICS[args["topic"]]["title"]
    b = brandmod.BRAND
    system = PROMPTS[args["prompt"]].format(
        name=b["name"], voice=b["voice"], banned=", ".join(b["banned"])
    )
    intro, by = None, {"tier": "offline", "model": "", "label": "deterministic offline drafter"}
    if ctx.get("live"):
        try:
            intro, by = llm.chat(system, f"Topic: {title}. Key fact: {facts[0] if facts else ''}",
                                 visitor=ctx.get("visitor", ""), max_tokens=70, timeout=45)
            intro = re.sub(r"\s+", " ", intro)[:400]
        except llm.GatewayUnavailable as exc:
            by = {"tier": "offline", "model": "", "label": f"offline drafter ({exc})"}
    if not intro:
        if ctx.get("gateway_note"):
            by = {"tier": "offline", "model": "", "label": f"offline drafter (gateway unavailable: {ctx['gateway_note']})"}
        intro = _offline_intro(title, facts, args["prompt"])
    bullets = "\n".join(f"- {f.rstrip('.')}. [{i + 1}]" for i, f in enumerate(facts))
    body = (f"{intro}\n\nWhat we found\n{bullets}\n\nTry this\nChange one thing this week "
            f"and taste the difference.\n\n{b['cta']}")
    slug = slug_for(args["topic"])
    return {"title": title, "slug": slug, "body": body, "written_by": by}


def _check(ctx: dict, args: dict) -> dict:
    first = brandmod.lint(args["title"], args["body"])
    body, final = args["body"], first
    if first:
        body = brandmod.revise(body)
        final = brandmod.lint(args["title"], body)
    return {"violations_first_pass": first, "violations_final": final, "passed": not final,
            "revised": body != args["body"], "title": args["title"], "body": body}


def _write(kind: str):
    def fn(ctx: dict, args: dict) -> dict:
        try:
            created = store.run_sql(
                "INSERT INTO cms (tenant, idem, kind, slug, title, body, run_id, created) "
                "VALUES (?,?,?,?,?,?,?,?)",
                ctx["tenant"], ctx["idem"], kind, args["slug"], args["title"], args["body"],
                ctx["run_id"], store.now(),
            )
            return {"cms_id": created, "created": True, "kind": kind, "slug": args["slug"]}
        except sqlite3.IntegrityError:
            row = store.one("SELECT id FROM cms WHERE idem=?", ctx["idem"])
            return {"cms_id": row["id"], "created": False, "kind": kind, "slug": args["slug"]}
    return fn


def _schedule(ctx: dict, args: dict) -> dict:
    try:
        sid = store.run_sql(
            "INSERT INTO schedules (tenant, idem, weekday, live, created) VALUES (?,?,?,?,?)",
            ctx["tenant"], ctx["idem"], args["weekday"], int(bool(ctx.get("live"))), store.now(),
        )
        return {"schedule_id": sid, "created": True, "weekday": args["weekday"]}
    except sqlite3.IntegrityError:
        row = store.one("SELECT id FROM schedules WHERE idem=?", ctx["idem"])
        return {"schedule_id": row["id"], "created": False, "weekday": args["weekday"]}


_WRITE_PROPS = {
    "slug": {"type": "string", "minLength": 1, "maxLength": 80},
    "title": {"type": "string", "minLength": 1, "maxLength": 120},
    "body": {"type": "string", "minLength": 1, "maxLength": 4000},
}
_WRITE = {"type": "object", "properties": _WRITE_PROPS, "required": ["slug", "title", "body"]}

TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("research_topic", "Fetch the top sources for a topic.",
         {"type": "object", "properties": {"topic": {"type": "string", "enum": sorted(TOPICS)}},
          "required": ["topic"]}, _research),
    Tool("get_brand_context", "Load brand voice, banned phrases, CTA and recent posts.",
         {"type": "object", "properties": {}, "required": []}, _brand_context),
    Tool("draft_post", "Draft the post from the research facts.",
         {"type": "object", "properties": {
             "topic": {"type": "string", "enum": sorted(TOPICS)},
             "facts": {"type": "array"},
             "prompt": {"type": "string", "enum": sorted(PROMPTS)}},
          "required": ["topic", "facts", "prompt"]}, _draft),
    Tool("brand_check", "Lint the draft against brand rules and revise mechanically.",
         {"type": "object", "properties": {"title": _WRITE_PROPS["title"], "body": _WRITE_PROPS["body"]},
          "required": ["title", "body"]}, _check),
    Tool("save_cms_draft", "Save the post to the CMS as a draft (not public).", _WRITE,
         _write("draft"), side_effect=True),
    Tool("publish_to_cms", "Publish the post live on the public site.", _WRITE,
         _write("published"), side_effect=True, needs_approval=True),
    Tool("schedule_weekly", "Re-run this task every week.",
         {"type": "object", "properties": {"weekday": {"type": "string",
          "enum": ["Mon", "Tue", "Wed", "Thu", "Fri"]}}, "required": ["weekday"]},
         _schedule, side_effect=True),
]}
