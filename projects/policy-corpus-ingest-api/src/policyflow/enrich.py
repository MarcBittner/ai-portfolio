"""Enrichment: code extracts the facts, a model writes the English summary and picks the topic,
code checks the model and keeps the rules' answer when it fails."""

from __future__ import annotations

import re

from . import llm

TOPICS = ["tech-industry", "trade-export", "data-ai-governance", "finance-property", "energy",
          "fiscal"]

ISSUERS = {
    "国务院办公厅": "General Office of the State Council", "国务院": "State Council",
    "工业和信息化部": "Ministry of Industry and Information Technology",
    "财政部": "Ministry of Finance", "商务部": "Ministry of Commerce",
    "国家互联网信息办公室": "Cyberspace Administration", "中国人民银行": "People's Bank of China",
}

TOPIC_KEYWORDS = {
    "tech-industry": ["半导体", "光刻", "芯片", "装备"],
    "trade-export": ["出口", "许可证", "管制"],
    "data-ai-governance": ["数据出境", "人工智能", "大模型", "备案", "个人信息"],
    "finance-property": ["房地产", "融资", "贷款", "住宅"],
    "energy": ["光伏", "多晶硅", "能耗", "并网"],
    "fiscal": ["专项债", "债券"],
}

_AMOUNT = re.compile(r"\d+(?:\.\d+)?(?:万)?亿元|\d+(?:\.\d+)?个基点|\d+(?:\.\d+)?万人|\d+个工作日")
_DATE = re.compile(r"\d{4}年(?:\d{1,2}月(?:\d{1,2}日)?|底)")

SYSTEM = ("You translate Chinese government notices into English. Output exactly two lines in "
          "English, nothing else:\nTOPIC: <one of " + ", ".join(TOPICS) + ">\n"
          "SUMMARY: <one English sentence of at most 25 words>")


def extract_facts(doc: dict) -> dict:
    text = doc["title"] + "\n" + doc["body"]
    issuer = doc["issuer"]
    return {
        "issuer": issuer,
        "issuer_en": ISSUERS.get(issuer, ""),
        "number": doc["number"],
        "amounts": sorted(set(_AMOUNT.findall(text))),
        "dates": sorted(set(_DATE.findall(doc["body"]))),
    }


def rule_topic(doc: dict) -> str:
    text = doc["title"] + doc["body"]
    scores = {t: sum(text.count(k) for k in ks) for t, ks in TOPIC_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else ""


def rule_summary(doc: dict, facts: dict, topic: str) -> str:
    who = facts["issuer_en"] or "An issuing body"
    parts = [f"{who} notice on {topic or 'an unclassified subject'}"]
    if facts["amounts"]:
        parts.append("figures in text: " + ", ".join(facts["amounts"]))
    if facts["dates"]:
        parts.append("dates in text: " + ", ".join(facts["dates"]))
    return "; ".join(parts) + "."


def parse_reply(text: str) -> tuple[str, str]:
    summary = topic = ""
    loose = []
    for line in text.splitlines():
        k, _, v = line.partition(":")
        k = k.strip().upper()
        if k == "SUMMARY":
            summary = v.strip()
        elif k == "TOPIC":
            topic = v.strip().lower()
        elif line.strip() and not line.startswith("English output"):
            loose.append(line.strip())
    return summary or " ".join(loose), topic


_CN_UNIT = {"万亿": 1e12, "亿": 1e8, "万": 1e4}
_EN_UNIT = {"trillion": 1e12, "billion": 1e9, "million": 1e6, "thousand": 1e3}


def source_values(text: str) -> list[float]:
    return [float(n) * _CN_UNIT[u] for n, u in re.findall(r"(\d+(?:\.\d+)?)(万亿|亿|万)", text)]


_SCALED = re.compile(r"(\d+(?:\.\d+)?)\s*(trillion|billion|million|thousand)", re.I)


def summary_values(summary: str) -> list[float]:
    return [float(n) * _EN_UNIT[u.lower()] for n, u in _SCALED.findall(summary)]


def unit_mismatches(summary: str, source: str) -> list[float]:
    ref = source_values(source)
    return [v for v in summary_values(summary)
            if not any(abs(v - r) <= 0.01 * r for r in ref)]


def check_model(summary: str, topic: str, doc: dict, tkw: str) -> list[dict]:
    """Each check is {name, ok, detail}; a failed check means the rules' answer is used."""
    source = doc["title"] + doc["body"]
    source_digits = set(re.findall(r"\d+(?:\.\d+)?", source))
    plain = _SCALED.sub(" ", summary)
    bad_numbers = [n for n in re.findall(r"\d+(?:\.\d+)?", plain) if n not in source_digits]
    bad_units = unit_mismatches(summary, source)
    words = len(summary.split())
    return [
        {"name": "summary present, 3-40 words", "ok": 3 <= words <= 40, "detail": f"{words} words"},
        {"name": "every number in the summary appears in the notice", "ok": not bad_numbers,
         "detail": "unsupported: " + ", ".join(bad_numbers) if bad_numbers else "all supported"},
        {"name": "scaled amounts match the notice (亿 = 10^8)", "ok": not bad_units,
         "detail": "no match for " + ", ".join(f"{v:.3g}" for v in bad_units) if bad_units
         else "ok"},
        {"name": "topic is in the allowed list", "ok": topic in TOPICS, "detail": topic or "empty"},
        {"name": "topic agrees with keyword rule", "ok": not tkw or topic == tkw,
         "detail": f"rule says {tkw or 'no match'}"},
    ]


def enrich(doc: dict, visitor: str = "") -> dict:
    facts = extract_facts(doc)
    tkw = rule_topic(doc)
    out = {"facts": facts, "rule_topic": tkw, "model": None, "checks": [], "summary_by": "rules",
           "topic_by": "rules", "note": ""}
    topic, summary = tkw, ""
    try:
        prompt = f"Notice:\n{doc['title']}\n{doc['body']}\n\nEnglish output (TOPIC then SUMMARY):"
        r = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=60)
    except llm.GatewayUnavailable as exc:
        out["note"] = f"No model answered ({exc}); facts and topic come from rules."
        r = None
    if r:
        m_summary, m_topic = parse_reply(r["text"])
        checks = check_model(m_summary, m_topic, doc, tkw)
        out["model"] = {"tier": r["tier"], "name": r["model"], "label": r["label"],
                        "raw": r["text"], "summary": m_summary, "topic": m_topic}
        out["checks"] = checks
        by_name = {c["name"]: c["ok"] for c in checks}
        if all(by_name[n] for n in ("summary present, 3-40 words",
                                    "every number in the summary appears in the notice",
                                    "scaled amounts match the notice (亿 = 10^8)")):
            summary, out["summary_by"] = m_summary, "model"
        else:
            out["note"] = "Model summary rejected by checks; the rules' summary is stored."
        if by_name["topic is in the allowed list"] and by_name["topic agrees with keyword rule"]:
            topic, out["topic_by"] = m_topic, "model"
        elif tkw:
            out["note"] += " Model topic rejected; the keyword rule's topic is stored."
        elif by_name["topic is in the allowed list"]:
            topic, out["topic_by"] = m_topic, "model"
    out["topic"] = topic
    out["summary"] = summary or rule_summary(doc, facts, topic)
    out["note"] = out["note"].strip()
    return out
