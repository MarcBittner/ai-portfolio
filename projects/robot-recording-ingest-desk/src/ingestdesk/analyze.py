from __future__ import annotations

from . import llm, plan
from . import profile as P

ASK_LIMIT = 3
MAX_FILES = 8
MAX_CHARS = 400_000


def _pending(rows_by: dict[str, list[dict]], profiles: list[dict]) -> dict[str, str]:
    out = {}
    for p in profiles:
        for c in p["columns"]:
            if c["kind"] == "number" and not plan.rule_semantic(c["name"]):
                out[f"{p['name']}:{c['name']}"] = llm.sem_prompt(p["name"], c["name"], [r.get(c["name"]) for r in rows_by[p["name"]]])
    return out


def analyze(files: dict[str, str], anchors: dict[str, str], use_model: bool, visitor: str = "") -> dict:
    if not files or len(files) > MAX_FILES or sum(len(t) for t in files.values()) > MAX_CHARS:
        raise P.ParseError(f"send 1 to {MAX_FILES} files, {MAX_CHARS // 1000} KB in all")
    rows_by = {n: P.parse(n, t) for n, t in files.items()}
    profiles = [P.profile(n, t) for n, t in files.items()]
    pending = _pending(rows_by, profiles)
    semantics: dict[str, str] = {}
    calls: list[dict] = []
    if use_model and llm.enabled():
        for key, prompt in pending.items():
            try:
                reply, tier, label = llm.call(llm.SEM_SYSTEM, prompt, 6, visitor)
            except Exception as exc:  # noqa: BLE001 - the gateway may be down or rate limited; the plan still works
                calls.append({"what": key, "ok": False, "note": llm.failure_note(exc)})
                continue
            word = llm.one_semantic(reply)
            if word:
                semantics[key] = word
            calls.append({"what": key, "ok": bool(word), "reply": reply[:40], "tier": tier, "label": label,
                          "note": "accepted: in the allowed word list" if word else "rejected: not an allowed word, column left unmapped"})
    the_plan = plan.build(profiles, semantics, anchors)
    return {"profiles": profiles, "plan": the_plan, "alignment": plan.alignment(profiles, the_plan), "script": plan.script(the_plan),
            "dry_run": plan.dry_run(the_plan, rows_by), "feedback": plan.feedback(profiles), "questions": plan.template_questions(profiles),
            "ask_limit": ASK_LIMIT, "pending_semantics": pending, "model_calls": calls, "model": llm.enabled()}


def draft_questions(files: dict[str, str], visitor: str = "") -> list[dict]:
    base = plan.template_questions([P.profile(n, t) for n, t in files.items()])
    for q in base[:ASK_LIMIT]:
        q["source"] = "template"
        if not llm.enabled():
            continue
        try:
            reply, tier, label = llm.call(llm.ASK_SYSTEM, llm.ask_prompt(q["stream"], q["kind"], q["detail"]), 50, visitor)
        except Exception as exc:  # noqa: BLE001
            q["model_note"] = llm.failure_note(exc)
            continue
        q.update(tier=tier, label=label)
        if llm.valid_question(reply, q["stream"], q["detail"]):
            q.update(model_question=reply.strip(), source="model")
        else:
            q["model_note"] = f"rejected, template kept: {reply.strip()[:80]!r} is not a short question naming the stream"
    for q in base[ASK_LIMIT:]:
        q["source"] = "template"
    return base
