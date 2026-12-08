"""Question -> MCP tool calls -> validated briefing.

Code plans and calls the tools through a real MCP client session. The model only phrases the
result, and its text is rejected unless every number and post id in it came from tool output."""

import asyncio
import json
import re
import time
from contextlib import asynccontextmanager

from mcp.shared.memory import create_connected_server_and_client_session

from signalmcp import llm, planner
from signalmcp.server import build_server

MAX_WORDS = 90
_NUM = re.compile(r"\d+(?:\.\d+)?")
_ID = re.compile(r"\[((?:microblog|video|forum):[a-z]+\d+)\]")
_SYSTEM = ("You brief a marketing team. Use only the facts given. Write two short sentences, "
           "under 45 words. Copy numbers exactly. Cite post ids in square brackets.")
_llm_slots = asyncio.Semaphore(2)


@asynccontextmanager
async def _session(url: str | None):
    if url:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client
        async with streamablehttp_client(url) as (r, w, _), ClientSession(r, w) as s:
            await s.initialize()
            yield s
    else:
        async with create_connected_server_and_client_session(
                build_server()._mcp_server) as s:
            yield s


def facts(steps: list[dict]) -> tuple[list[str], set[str]]:
    lines: list[str] = []
    ids: set[str] = set()
    for s in steps:
        r = s["result"]
        if not s["ok"]:
            continue
        if s["tool"] == "topic_trend":
            spikes = ", ".join(
                f"{d['date']} ({d['posts']} posts, z {d['z']})"
                for d in r["daily"] if d["spike"]) or "none"
            lines.append(
                f"{r['brand']} over {r['days']} days: {r['total_posts']} posts, net sentiment "
                f"{r['net_sentiment']}, spike days: {spikes}, top tags: "
                f"{', '.join(r['top_tags']) or 'none'}.")
        elif s["tool"] == "search_posts":
            lines.append(f"{r['total_matches']} matching posts, showing {r['returned']}:")
            for p in r["posts"]:
                ids.add(p["id"])
                lines.append(f"[{p['id']}] sentiment {p['sentiment']}: {p['text']}")
        elif s["tool"] == "compare_brands":
            for b in r["brands"]:
                lines.append(f"{b['brand']}: {b['posts']} posts, share {b['share']}, "
                             f"net sentiment {b['net_sentiment']} over {r['days']} days.")
        elif s["tool"] == "get_post":
            ids.add(r["id"])
            lines.append(f"[{r['id']}] {r['date']} sentiment {r['sentiment']}: {r['text']}")
        elif s["tool"] == "ingest_status":
            lines.append(
                f"{r['posts']} posts stored; accepted {r['accepted']}, duplicate "
                f"{r['duplicate']}, rejected {r['rejected']}, dead letters {r['dead_letters']}; "
                f"newest post {r['as_of']}, lag {r['lag_hours']} hours.")
    return lines, ids


def _canon(number: str) -> str:
    return number.lstrip("0") or "0" if "." not in number else number


def validate(answer: str, fact_lines: list[str], ids: set[str]) -> str | None:
    """None when the narration is grounded, else the reason it was rejected."""
    if not answer.strip():
        return "empty answer"
    if len(answer.split()) > MAX_WORDS:
        return "answer too long"
    allowed = {_canon(n) for n in _NUM.findall(" ".join(fact_lines))}
    bad = [n for n in _NUM.findall(_ID.sub("", answer)) if _canon(n) not in allowed]
    if bad:
        return f"number {bad[0]} is not in the tool output"
    cited = [c for c in _ID.findall(answer) if c not in ids]
    if cited:
        return f"post id {cited[0]} was not returned by any tool"
    return None


def template(fact_lines: list[str]) -> str:
    return " ".join(fact_lines[:4])


async def ask(question: str, visitor: str = "", mcp_url: str | None = None) -> dict:
    started = time.monotonic()
    plan = planner.plan(question)
    base = {"question": question, "plan_days": plan.days, "steps": []}
    if plan.abstain:
        return {**base, "answer": plan.abstain, "source": "abstain", "tier": None,
                "label": "No tool was called.", "rejected": None, "evidence": [],
                "ms": int((time.monotonic() - started) * 1000)}
    steps: list[dict] = []
    async with _session(mcp_url) as session:
        queue = list(plan.steps)
        while queue:
            step = queue.pop(0)
            res = await session.call_tool(step.tool, step.args)
            result = res.structuredContent or {}
            if "result" in result and len(result) == 1:
                result = result["result"]
            text = "" if not res.isError else (res.content[0].text if res.content else "error")
            steps.append({"tool": step.tool, "args": step.args, "ok": not res.isError,
                          "result": result if not res.isError else {"error": text},
                          "tokens": max(1, len(json.dumps(result)) // 4)})
            nxt = planner.follow_up(step, result, plan.days) if not res.isError else None
            if nxt and len(steps) < 4:
                queue.append(nxt)
    lines, ids = facts(steps)
    answer, source, tier, label, rejected = template(lines), "template", None, "", None
    if not llm.configured():
        label = "Template answer: no model gateway configured."
    else:
        try:
            async with _llm_slots:
                reply = await asyncio.to_thread(
                    llm.chat, _SYSTEM, "\n".join(lines), visitor)
            rejected = validate(reply.text, lines, ids)
            tier, label = reply.tier, reply.label
            if rejected is None:
                answer, source = reply.text, "model"
            else:
                label = (f"Model answer rejected ({rejected}); showing the template. "
                         f"{reply.label}").strip()
        except llm.GatewayUnavailable as exc:
            label = f"Template answer: {exc}."
    return {**base, "steps": steps, "answer": answer, "source": source, "tier": tier,
            "label": label, "rejected": rejected, "evidence": sorted(ids),
            "ms": int((time.monotonic() - started) * 1000)}
