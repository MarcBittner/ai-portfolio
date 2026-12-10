import re

from cisd.data import CLASSES

CLASSIFY = ("You label infrastructure incidents by root failure type. Types: "
            + "; ".join(f"{k} = {v}" for k, v in CLASSES.items())
            + ". Reply with one word from that list, or unclear if the writeup does not say what failed.")

MEMO = ("You write one line of an infrastructure operating review. Use only the facts given. "
        "Reply with exactly two short sentences: why this work comes first, citing the ids in square brackets, "
        "then who owns it. No new numbers.")


def facts(item: dict) -> str:
    cites = item["incidents"] + item["critical_refs"]
    why = []
    if item["incidents"]:
        why.append(f"incidents {' '.join(f'[{i}]' for i in item['incidents'])} cost {item['minutes']} minutes")
    if item["critical_refs"]:
        why.append(f"it closes critical risk {' '.join(f'[{r}]' for r in item['critical_refs'])}")
    if item["monthly_usd"]:
        why.append(f"it saves {item['monthly_usd']} dollars a month")
    owner = item["owner"] or "no one yet"
    return (f"Work: {item['title']}. Facts: {'; '.join(why)}. Effort: {item['weeks']} engineer-weeks. "
            f"Owner: {owner}." + (f" Cite {' '.join(f'[{c}]' for c in cites)}." if cites else ""))


def verify_memo(text: str, item: dict) -> str:
    """Empty string means the line may be shown as accepted."""
    cites = set(item["incidents"] + item["critical_refs"])
    found = set(re.findall(r"\b[ICDLSR]\d+\b", text))
    if found - cites - {item["id"]}:
        return f"cites {sorted(found - cites - {item['id']})[0]}, which is not in the facts"
    if cites and not found & cites:
        return "cites none of the evidence"
    allowed = set(re.findall(r"\d+", facts(item)))
    for n in re.findall(r"(?<![A-Za-z])\d+", text.replace(",", "")):
        if n not in allowed:
            return f"figure {n} is not in the facts"
    if item["owner"] and item["owner"].lower() not in text.lower():
        return f"does not name the owner ({item['owner']})"
    return ""
