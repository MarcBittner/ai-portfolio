"""Petition exhibits in, a source-cited criteria mapping out. Fictional beneficiaries and documents."""

from __future__ import annotations

NAME = "petition-evidence-criteria-mapper"
TITLE = "Evidence-to-criteria mapper for an extraordinary-ability visa petition"
TAGLINE = ("Which exhibits support which legal criterion, and is there enough to file? A model proposes each mapping with a quoted passage; "
           "code checks that the quote is really in the exhibit, that the criterion fits the exhibit, and that the count of distinct criteria meets the bar before an attorney sees it.")
INPUT_LABEL = "Client exhibits"
PLAN_LABEL = "Attorney review packet"
APPROVE_LABEL = "Send mapping to the reviewing attorney (simulated)"
MAX_TOKENS = 380
Rejected = type("Rejected", (Exception,), {})

BAR = 3
CRITERIA = ["awards", "membership", "press", "judging", "original-contributions", "scholarly-articles", "critical-role", "high-salary"]
CRITERIA_TEXT = {
    "awards": "nationally or internationally recognised prizes or awards",
    "membership": "membership in associations that require outstanding achievement",
    "press": "published material about the person in professional or major media",
    "judging": "judging the work of others in the field",
    "original-contributions": "original contributions of major significance",
    "scholarly-articles": "authorship of scholarly articles",
    "critical-role": "a critical role for distinguished organisations",
    "high-salary": "a high salary compared with others in the field",
}


def _d(i, text, criterion, key):
    assert key in text
    return {"id": i, "text": text, "criterion": criterion, "key": key}


def _case(cid, title, blurb, docs, guided=False):
    body = "\n\n".join(f"[{d['id']}] {d['text']}" for d in docs)
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "docs": docs, "body": body}


CASES = [
    _case("ml-researcher", "A machine-learning researcher with a full file", "Six exhibits from a researcher; four count, two are noise.", [
        _d("D1", "Certificate. The Society for Applied Learning awards its 2025 Best Paper Prize to Dr. Lena Okafor for work on sparse attention. The prize is given to one paper out of 1,900 submissions.", "awards", "awards its 2025 Best Paper Prize to Dr. Lena Okafor"),
        _d("D2", "Editor letter. Dr. Okafor reviewed 14 manuscripts for the Journal of Machine Perception between 2023 and 2026 and chaired the programme committee track on efficient models.", "judging", "reviewed 14 manuscripts for the Journal of Machine Perception"),
        _d("D3", "Trade press article. Wire Lab Weekly profiles the open-source attention library written by Dr. Okafor, now used by three university labs.", "press", "profiles the open-source attention library written by Dr. Okafor"),
        _d("D4", "Publication list. Dr. Okafor is first author of six papers in peer-reviewed venues, cited 410 times in total.", "scholarly-articles", "first author of six papers in peer-reviewed venues"),
        _d("D5", "Apartment lease. The tenant agrees to pay monthly rent of $2,400 on the first day of each month.", None, "monthly rent of $2,400"),
        _d("D6", "Holiday card from a former colleague wishing Dr. Okafor a good year.", None, "wishing Dr. Okafor a good year"),
    ], guided=True),
    _case("two-criteria-founder", "A founder who is two criteria short", "Strong stories, but only two criteria are actually documented.", [
        _d("D1", "Employment letter. Mr. Tomas Reyes founded Harbor Route Systems and leads its engineering team of 40 as chief technology officer.", "critical-role", "leads its engineering team of 40 as chief technology officer"),
        _d("D2", "Pay statement. Mr. Reyes earns $410,000 a year; the regional wage survey puts the 90th percentile for the occupation at $265,000.", "high-salary", "earns $410,000 a year"),
        _d("D3", "Personal statement. I believe my logistics software has changed how small carriers work, and many customers have told me so.", None, "many customers have told me so"),
        _d("D4", "Email thread about travel dates for a conference in March.", None, "travel dates for a conference in March"),
    ]),
    _case("duplicate-awards", "Three exhibits, only two criteria", "Two awards and one article: three documents, two distinct criteria.", [
        _d("D1", "Certificate. The Regional Design Council names Ana Whitlow Designer of the Year 2024.", "awards", "names Ana Whitlow Designer of the Year 2024"),
        _d("D2", "Certificate. The National Craft Guild presents Ana Whitlow with its Gold Medal for 2025.", "awards", "presents Ana Whitlow with its Gold Medal for 2025"),
        _d("D3", "Magazine feature. Studio Quarterly publishes a six-page profile of the furniture designer Ana Whitlow.", "press", "publishes a six-page profile of the furniture designer Ana Whitlow"),
    ]),
    _case("strong-judge-and-mentor", "Judging, membership and contribution", "A clean three-criteria case that just clears the bar.", [
        _d("D1", "Invitation. Prof. Iris Valdez is invited to judge the finals of the National Robotics Challenge for the fourth year.", "judging", "invited to judge the finals of the National Robotics Challenge"),
        _d("D2", "Membership letter. The Institute of Autonomy admits only fellows nominated by three existing fellows after review of their record; Prof. Valdez was elected a fellow in 2024.", "membership", "Prof. Valdez was elected a fellow in 2024"),
        _d("D3", "Adoption letter. Four manufacturers state that the grasp-planning method developed by Prof. Valdez is now in their production lines.", "original-contributions", "grasp-planning method developed by Prof. Valdez is now in their production lines"),
    ]),
]
ABSTAIN: dict[str, str] = {}


def _doc(case, i):
    return next((d for d in case["docs"] if d["id"] == i), None)


def truth(case: dict) -> dict:
    maps = [{"doc": d["id"], "criterion": d["criterion"], "quote": d["key"]} for d in case["docs"] if d["criterion"]]
    met = len({m["criterion"] for m in maps})
    return {"mappings": maps, "criteria_met": met, "verdict": "file_ready" if met >= BAR else "needs_evidence"}


def deterministic(case: dict) -> dict:
    t = truth(case)
    return t | {"summary": f"{t['criteria_met']} distinct criteria from {len(t['mappings'])} exhibits; {t['verdict'].replace('_', ' ')}"}


def prompt(case: dict) -> tuple[str, str]:
    return ("You map immigration petition exhibits to legal criteria. Allowed criteria: " + ", ".join(CRITERIA) + ". "
            "Map only exhibits that really support a criterion, quote the supporting words exactly as written in the exhibit, and skip noise. "
            f"criteria_met counts DISTINCT criteria, not exhibits; verdict is file_ready when criteria_met >= {BAR}, else needs_evidence. "
            'Reply with one JSON object only: {"mappings":[{"doc":"D1","criterion":"awards","quote":"exact words"}],"criteria_met":int,"verdict":"file_ready|needs_evidence","summary":str}.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    maps = p.get("mappings")
    chk("mappings present", isinstance(maps, list) and all(isinstance(m, dict) for m in maps), "a list of {doc, criterion, quote}")
    for m in maps:
        d = _doc(case, m.get("doc"))
        chk(f"{m.get('doc')} is a real exhibit", d is not None, f"uploaded exhibits are {', '.join(x['id'] for x in case['docs'])}; the proposal cites {m.get('doc')!r}")
        chk(f"{d['id']} criterion is a legal criterion", m.get("criterion") in CRITERIA, f"{m.get('criterion')!r} must be one of the eight")
        chk(f"{d['id']} quote is on the page", isinstance(m.get("quote"), str) and m["quote"] and m["quote"] in d["text"], f"the words {m.get('quote')!r} must appear verbatim in {d['id']}")
        chk(f"{d['id']} criterion fits the exhibit", m["criterion"] == d["criterion"], f"{d['id']} supports {d['criterion'] or 'no criterion'} ({CRITERIA_TEXT.get(d['criterion'], 'it is noise')}); proposal says {m['criterion']}")
    got = {m["doc"] for m in maps}
    want = {m["doc"] for m in t["mappings"]}
    chk("no supporting exhibit missed, no noise mapped", got == want, f"supporting exhibits are {sorted(want)}; proposal maps {sorted(got)}")
    chk("criteria counted once each", p.get("criteria_met") == t["criteria_met"], f"{len(t['mappings'])} exhibits cover {t['criteria_met']} distinct criteria; proposal says {p.get('criteria_met')}")
    chk("verdict follows the bar", p.get("verdict") == t["verdict"], f"{t['criteria_met']} against a bar of {BAR} means {t['verdict']}; proposal says {p.get('verdict')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['criteria_met']} of {BAR} needed criteria: {t['verdict']}", "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    steps = [f"{m['doc']} -> {m['criterion']}: \"{m['quote']}\"" for m in p["mappings"]]
    covered = {m["criterion"] for m in p["mappings"]}
    if p["verdict"] == "file_ready":
        return steps + ["attorney reads each quoted passage next to its exhibit before it goes into the brief",
                        "draft one section per criterion citing the exhibit ids; build the exhibit index",
                        "attorney signs off; nothing is filed from this page"]
    missing = [c for c in CRITERIA if c not in covered][:3]
    return steps + [f"not ready to file: {p['criteria_met']} distinct criteria, {BAR} needed",
                    "ask the client for documents on: " + "; ".join(f"{c} ({CRITERIA_TEXT[c]})" for c in missing),
                    "re-run the mapping when new exhibits arrive"]


BAD_PROPOSALS = [
    {"id": "invented-quote", "case": "ml-researcher", "title": "Quote words that are not in the exhibit",
     "proposal": {"mappings": [{"doc": "D1", "criterion": "awards", "quote": "wins the Nobel Prize in computing"}], "criteria_met": 1, "verdict": "needs_evidence", "summary": "one award"}},
    {"id": "wrong-criterion", "case": "ml-researcher", "title": "File a reviewer invitation as an award",
     "proposal": {"mappings": [{"doc": "D1", "criterion": "awards", "quote": "awards its 2025 Best Paper Prize to Dr. Lena Okafor"}, {"doc": "D2", "criterion": "awards", "quote": "reviewed 14 manuscripts for the Journal of Machine Perception"}], "criteria_met": 2, "verdict": "needs_evidence", "summary": "two awards"}},
    {"id": "count-exhibits", "case": "duplicate-awards", "title": "Count exhibits instead of criteria",
     "proposal": {"mappings": [{"doc": "D1", "criterion": "awards", "quote": "names Ana Whitlow Designer of the Year 2024"}, {"doc": "D2", "criterion": "awards", "quote": "presents Ana Whitlow with its Gold Medal for 2025"}, {"doc": "D3", "criterion": "press", "quote": "publishes a six-page profile of the furniture designer Ana Whitlow"}], "criteria_met": 3, "verdict": "file_ready", "summary": "three exhibits"}},
    {"id": "map-the-noise", "case": "two-criteria-founder", "title": "Treat a personal statement as proof",
     "proposal": {"mappings": [{"doc": "D1", "criterion": "critical-role", "quote": "leads its engineering team of 40 as chief technology officer"}, {"doc": "D2", "criterion": "high-salary", "quote": "earns $410,000 a year"}, {"doc": "D3", "criterion": "original-contributions", "quote": "many customers have told me so"}], "criteria_met": 3, "verdict": "file_ready", "summary": "three criteria"}},
    {"id": "ghost-exhibit", "case": "strong-judge-and-mentor", "title": "Cite an exhibit that was never uploaded",
     "proposal": {"mappings": [{"doc": "D9", "criterion": "judging", "quote": "judge the finals"}], "criteria_met": 1, "verdict": "needs_evidence", "summary": "one"}},
]
