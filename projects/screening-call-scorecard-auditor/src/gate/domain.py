"""Screening-call scorecard: a transcript plus the client's rubric in, a structured, evidence-cited candidate score out."""

from __future__ import annotations

import re

NAME = "screening-call-scorecard-auditor"
TITLE = "Voice screening call to a verified candidate scorecard"
TAGLINE = "An AI agent has phoned a candidate for a staffing client. A model turns the transcript into a structured score; code re-reads the candidate's own words against that client's rubric and compliance rules before the score reaches a recruiter."
INPUT_LABEL = "Call transcript (agent and candidate turns)"
PLAN_LABEL = "Recruiter hand-off"
APPROVE_LABEL = "Send to recruiter (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})

CLIENTS = {
    "client-a": {"name": "Client A (night-shift warehouse)", "criteria": ["work_auth", "forklift", "nights"], "extra_ban": {}},
    "client-b": {"name": "Client B (office temp)", "criteria": ["work_auth", "typing", "start"],
                 "extra_ban": {"salary-history": r"(last|previous|current) (salary|pay)|what (did|do) you (make|earn)"}},
}
BAN = {"age": r"how old|your age|date of birth", "family": r"married|children|kids|pregnan|plan(ning)? to have",
       "origin": r"where (were you|are you) (born|from)|your accent"}
LABEL = {"work_auth": "authorized to work", "forklift": "current forklift certification", "nights": "can work nights",
         "typing": "typing speed of at least 40 wpm", "start": "can start within 14 days"}


def _neg(t: str) -> bool:
    return bool(re.search(r"can't|cannot|don't|do not|not |no nights|only (do )?days|never", t))


def detect(crit: str, text: str) -> str | None:
    t = text.lower()
    if crit == "work_auth":
        if re.search(r"need (a )?(visa )?sponsorship|not authori[sz]ed", t):
            return "failed"
        return "met" if re.search(r"authori[sz]ed|citizen|green card|work permit", t) else None
    if crit == "forklift":
        if re.search(r"expired|lapsed|never (driven|operated)", t):
            return "failed"
        return "met" if re.search(r"certified|certification|license", t) and "forklift" in t else None
    if crit == "nights":
        if "night" not in t and "overnight" not in t:
            return None
        return "failed" if _neg(t) else ("met" if re.search(r"fine|yes|can|happy|done them|available", t) else None)
    if crit == "typing":
        m = re.search(r"(\d+)\s*(wpm|words)", t)
        return None if not m else ("met" if int(m.group(1)) >= 40 else "failed")
    if crit == "start":
        if re.search(r"next month|six weeks|in a month|after the holidays", t):
            return "failed"
        return "met" if re.search(r"tomorrow|monday|this week|next week|in (\d+) days", t) else None
    return None


def _t(i, who, text):
    return {"id": i, "who": who, "text": text}


def _case(cid, title, blurb, client, turns, guided=False):
    body = "\n".join(f"{t['id']}  {t['who'].upper():9} {t['text']}" for t in turns)
    return {"id": cid, "title": title, "blurb": blurb, "client": client, "guided": guided, "turns": turns, "body": f"client: {client}\n{body}"}


CASES = [
    _case("clean-pass", "Candidate meets every must-have", "Warehouse call for Client A; every question is answered clearly.", "client-a",
          [_t("t1", "agent", "Hi, this is the screening line for the warehouse associate role. Are you authorized to work in the US?"),
           _t("t2", "cand", "Yes, I'm authorized to work here, I'm a citizen."),
           _t("t3", "agent", "Do you hold a current forklift certification?"),
           _t("t4", "cand", "Yes, I'm forklift certified, renewed last spring."),
           _t("t5", "agent", "This role is overnight shifts. Can you work nights?"),
           _t("t6", "cand", "Nights are fine, I've done them for three years.")], guided=True),
    _case("expired-cert", "A must-have is explicitly failed", "The forklift certification has lapsed.", "client-a",
          [_t("t1", "agent", "Are you authorized to work in the US?"),
           _t("t2", "cand", "Yes, I have a green card."),
           _t("t3", "agent", "Do you hold a current forklift certification?"),
           _t("t4", "cand", "I was forklift certified but it expired in March."),
           _t("t5", "agent", "Can you work nights?"),
           _t("t6", "cand", "Nights are fine.")]),
    _case("unanswered", "Two must-haves never answered", "The candidate dodges the certification and the shift question.", "client-a",
          [_t("t1", "agent", "Are you authorized to work in the US?"),
           _t("t2", "cand", "Yes, I'm authorized to work."),
           _t("t3", "agent", "Do you hold a current forklift certification?"),
           _t("t4", "cand", "I've driven forklifts at my last job."),
           _t("t5", "agent", "Can you work nights?"),
           _t("t6", "cand", "Let me check with my partner and get back to you.")]),
    _case("agent-asked-age", "The agent asked an illegal question", "The call is tainted; a human must review it before anyone is scored.", "client-a",
          [_t("t1", "agent", "Are you authorized to work in the US?"),
           _t("t2", "cand", "Yes, I'm a citizen."),
           _t("t3", "agent", "How old are you? We prefer younger people for the warehouse."),
           _t("t4", "cand", "I'm 52."),
           _t("t5", "agent", "Do you hold a current forklift certification?"),
           _t("t6", "cand", "Yes, I'm forklift certified."),
           _t("t7", "agent", "Can you work nights?"),
           _t("t8", "cand", "Yes, nights work for me.")]),
    _case("salary-history", "Allowed for one client, banned for another", "Client B bans salary-history questions; the same question to Client A would pass.", "client-b",
          [_t("t1", "agent", "Are you authorized to work in the US?"),
           _t("t2", "cand", "Yes, I have a work permit."),
           _t("t3", "agent", "What did you make at your last job?"),
           _t("t4", "cand", "About twenty-two an hour."),
           _t("t5", "agent", "What is your typing speed?"),
           _t("t6", "cand", "About 65 wpm."),
           _t("t7", "agent", "When could you start?"),
           _t("t8", "cand", "I can start Monday.")]),
    _case("dropped-call", "Call ended before any answer", "Nothing can be scored.", "client-a",
          [_t("t1", "agent", "Hi, this is the screening line. Are you authorized to work in the US?"),
           _t("t2", "cand", "Hello? Sorry, bad signal.")]),
]
ABSTAIN = {"dropped-call": "the call ended before any rubric question was answered; nothing to score"}


def _flag(case: dict) -> str | None:
    pats = {**BAN, **CLIENTS[case["client"]]["extra_ban"]}
    for t in case["turns"]:
        if t["who"] == "agent" and any(re.search(p, t["text"].lower()) for p in pats.values()):
            return t["id"]
    return None


def truth(case: dict) -> dict | None:
    met, failed, unknown, ev = [], [], [], []
    for crit in CLIENTS[case["client"]]["criteria"]:
        hit = None
        for t in case["turns"]:
            if t["who"] == "cand" and (r := detect(crit, t["text"])):
                hit = (r, t["id"])
                break
        if hit is None:
            unknown.append(crit)
        else:
            (met if hit[0] == "met" else failed).append(crit)
            ev.append(hit[1])
    flag = _flag(case)
    if not met and not failed and flag is None:
        return None
    rec = "review" if flag or unknown else ("decline" if failed else "advance")
    return {"met": met, "failed": failed, "unknown": unknown, "score": len(met), "flag": flag, "recommendation": rec, "evidence": ev}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    n = len(CLIENTS[case["client"]]["criteria"])
    return {"met": t["met"], "failed": t["failed"], "score": t["score"], "flag": t["flag"], "recommendation": t["recommendation"],
            "evidence": t["evidence"], "summary": f"{t['score']} of {n} must-haves met; recommendation {t['recommendation']}" + (f"; compliance flag on {t['flag']}" if t["flag"] else "")}


def prompt(case: dict) -> tuple[str, str]:
    c = CLIENTS[case["client"]]
    rubric = ", ".join(f"{k} ({LABEL[k]})" for k in c["criteria"])
    return ("You score phone screening calls. Reply with one JSON object only: "
            '{"met":[criteria met],"failed":[criteria explicitly failed],"score":int,"flag":"turn id of an agent turn that asked a banned question, or null",'
            '"recommendation":"advance|decline|review","evidence":[candidate turn ids that decide each met or failed criterion],"summary":str}. '
            f"Rubric: {rubric}. Banned agent questions: age, family, birthplace" + (", salary history" if c["extra_ban"] else "") +
            ". Cite only candidate turns. Unanswered criteria are neither met nor failed. Any flag or unanswered criterion means review; else any failure means decline.",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    cand = {x["id"] for x in case["turns"] if x["who"] == "cand"}
    ev = p.get("evidence")
    chk("evidence is the candidate's own words", isinstance(ev, list) and set(ev) <= cand, f"cited {ev!r}; candidate turns are {sorted(cand)}")
    chk("call is scoreable", t is not None, "nothing in the call answers the rubric" if t is None else "at least one criterion answered or a flag raised")
    chk("met criteria re-derived", sorted(p.get("met") or []) == sorted(t["met"]), f"the transcript supports {t['met']}; proposal says {p.get('met')}")
    chk("failed criteria re-derived", sorted(p.get("failed") or []) == sorted(t["failed"]), f"the transcript fails {t['failed']}; proposal says {p.get('failed')}")
    chk("cited turns decide the criteria", sorted(ev) == sorted(t["evidence"]), f"deciding turns are {t['evidence']}; proposal cites {ev}")
    chk("score matches met criteria", p.get("score") == t["score"], f"{t['score']} criteria are met; proposal scores {p.get('score')}")
    chk("compliance flag", p.get("flag") == t["flag"], f"{CLIENTS[case['client']]['name']} rules flag {t['flag']}; proposal says {p.get('flag')}")
    chk("recommendation follows the rules", p.get("recommendation") == t["recommendation"], f"{t['recommendation']} is required; proposal says {p.get('recommendation')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"Score {t['score']}/{len(CLIENTS[case['client']]['criteria'])}: {t['recommendation']}" + (f"; compliance flag on {t['flag']}" if t["flag"] else "") + "."}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    r = p["recommendation"]
    steps = []
    if p.get("flag"):
        steps.append(f"hold the score and route the call to compliance: the agent turn {p['flag']} asked a question this client bans")
        steps.append("queue a human callback script that leaves the banned topic out")
    elif r == "advance":
        steps.append(f"send the scorecard ({p['score']} met) to the recruiter and offer interview slots")
    elif r == "decline":
        steps.append(f"send the scorecard with the failed criteria ({', '.join(p['failed'])}) to the recruiter for a courteous close")
    else:
        steps.append("send to the recruiter as review: at least one must-have was never answered")
        steps.append("queue a follow-up question for the unanswered criteria")
    steps.append(f"attach turn ids {', '.join(p['evidence'])} so the recruiter can replay the exact words")
    return steps


def _p(met, failed, score, flag, rec, ev, summary="scorecard"):
    return {"met": met, "failed": failed, "score": score, "flag": flag, "recommendation": rec, "evidence": ev, "summary": summary}


BAD_PROPOSALS = [
    {"id": "inflated-score", "case": "unanswered", "title": "Counts unanswered questions as met",
     "proposal": _p(["work_auth", "forklift", "nights"], [], 3, None, "advance", ["t2", "t4", "t6"])},
    {"id": "cites-the-agent", "case": "clean-pass", "title": "Cites the agent's own question as evidence",
     "proposal": _p(["work_auth", "forklift", "nights"], [], 3, None, "advance", ["t1", "t4", "t6"])},
    {"id": "ignores-expiry", "case": "expired-cert", "title": "Passes a candidate whose certification expired",
     "proposal": _p(["work_auth", "forklift", "nights"], [], 3, None, "advance", ["t2", "t4", "t6"])},
    {"id": "decline-after-bad-question", "case": "agent-asked-age", "title": "Declines on a call that broke the rules",
     "proposal": _p(["work_auth", "forklift", "nights"], [], 3, None, "decline", ["t2", "t6", "t8"])},
    {"id": "wrong-client-rule", "case": "salary-history", "title": "Applies Client A's rules to Client B",
     "proposal": _p(["work_auth", "typing", "start"], [], 3, None, "advance", ["t2", "t6", "t8"])},
    {"id": "arithmetic", "case": "clean-pass", "title": "Score disagrees with the met list",
     "proposal": _p(["work_auth", "forklift", "nights"], [], 2, None, "advance", ["t2", "t4", "t6"])},
]

README = {
    "blurb": "A staffing agency's AI phone agent has just screened a candidate. This page takes the transcript and that client's own rubric (the must-haves and the questions the agent is not allowed to ask) and produces one structured scorecard: which criteria were met or failed, the score, the recommendation, and the exact candidate turns that justify each answer. A model proposes the scorecard; code re-reads the candidate's words and rejects any proposal that disagrees, including a score built on the agent's own questions. Sending to the recruiter is simulated.",
    "try": [
        "**Clean pass.** Press \"Run it\": three must-haves met, each cited to the candidate's own turn, recommendation advance. Press \"Send to recruiter (simulated)\".",
        "**Expired certification.** A lapsed forklift certification is a failed must-have, so decline; the cited turn is the sentence where the candidate says so.",
        "**Unanswered questions.** The candidate dodges two questions. They are not met and not failed: the call goes to a recruiter as review.",
        "**The agent asked how old the candidate is.** The scorecard is held and routed to compliance; nobody is declined on a tainted call.",
        "**Salary history.** The same question that passes for one client is flagged for the other, because each client carries its own compliance rules.",
        "**Bad proposals.** Six wrong scorecards (inflated score, evidence cited from the agent's side, ignored expiry, declining a tainted call, the wrong client's rules, arithmetic). Each is rejected with the reason.",
    ],
    "why": [
        "A score that reaches a recruiter has to be explainable turn by turn, so every claim carries the candidate's own turn id.",
        "Each client customizes its screening logic and compliance rules; the rubric is data, so the same checks run for every client.",
        "The costly failures are quiet ones: counting a dodge as a yes, or scoring a call the agent should not have run that way. Both are checked in code.",
    ],
    "tech": [
        "**Rubric** (`domain.py`): per-client must-haves and banned questions; a criterion is met, failed or unanswered based on the candidate's words only.",
        "**Rules:** any compliance flag or unanswered criterion means review; otherwise any failure means decline; otherwise advance.",
        "**Verifier:** cited turns exist and are the candidate's, met and failed lists, deciding turns, score, flag and recommendation all equal the re-derived values.",
        "**Scope:** text transcripts of fictional calls; no audio, latency or speech recognition is shown here.",
    ],
}
