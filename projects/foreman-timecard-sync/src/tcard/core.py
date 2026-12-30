"""Note parsing and queue sync. Pure functions; the caller holds all state."""
import re

CREW = ["Ana", "Ben", "Cruz", "Dee"]
CODES = {"2100": "Trenching", "3000": "Pipe laying", "3300": "Concrete", "4100": "Backfill"}
WORDS = {"trench": "2100", "pipe": "3000", "concrete": "3300", "pour": "3300", "backfill": "4100"}
DAY_MAX = 16.0


def parse(text: str) -> dict:
    lines, problems, last = {}, [], None
    clauses = re.split(r"[;,\n]|\.(?!\d)|\band\b(?=[^;,\n]*\d)(?=\s*(?:\d|" + "|".join(CREW) + r"))", text, flags=re.I)
    carry: list[str] = []
    for raw in clauses:
        clause = raw.strip()
        if not clause:
            continue
        low = clause.lower()
        names = [n for n in CREW if re.search(rf"\b{n.lower()}\b", low)]
        numbers = re.findall(r"(?<![\d.\-])\d{1,3}(?:\.\d+)?(?![\d.])", low)
        codes = [c for c in re.findall(r"\b\d{4}\b", low) if c in CODES]
        codes += [c for w, c in WORDS.items() if re.search(rf"\b{w}", low)]
        codes = list(dict.fromkeys(codes))
        if names and not numbers and not codes:
            carry += names
            continue
        if not names and re.match(r"(?:(?:and|then|plus|also)\s+)*\d", low):
            names = last or []
        names = carry + [n for n in names if n not in carry]
        carry = []
        why = None
        if not names:
            why = "no crew member named"
        elif len(numbers) != 1:
            why = "need exactly one hours figure"
        elif not 0 < float(numbers[0]) <= DAY_MAX:
            why = f"hours must be above 0 and at most {DAY_MAX:g}"
        elif len(codes) != 1:
            why = "need exactly one known cost code"
        if why:
            problems.append({"text": clause, "why": why})
            last = None
            continue
        last = names
        for n in names:
            key = (n, codes[0])
            if key in lines:
                problems.append({"text": clause, "why": f"{n} already has a line for {codes[0]} in this note"})
            else:
                lines[key] = {"worker": n, "code": codes[0], "hours": float(numbers[0])}
    problems += [{"text": n, "why": "name with no hours"} for n in carry]
    return {"lines": list(lines.values()), "problems": problems}


def sync(office: list[dict], ops: list[dict], applied: list[str]) -> dict:
    book = {(r["worker"], r["code"]): dict(r) for r in office}
    done = list(dict.fromkeys(applied))
    results = []
    for op in ops:
        key = (op["worker"], op["code"])
        cur = book.get(key)
        version = cur["version"] if cur else 0
        out = {"id": op["id"], "worker": op["worker"], "code": op["code"], "hours": op["hours"]}
        if op["id"] in done:
            out["status"] = "duplicate"
        elif cur and cur["hours"] == op["hours"]:
            out["status"] = "same"
            done.append(op["id"])
        elif version != op["base"]:
            out.update(status="conflict", office_hours=cur["hours"] if cur else 0, office_version=version)
        else:
            total = op["hours"] + sum(r["hours"] for k, r in book.items() if k[0] == key[0] and k != key)
            if total > DAY_MAX:
                out.update(status="refused", why=f"{op['worker']} would have {total:g} h; the day limit is {DAY_MAX:g}")
            else:
                book[key] = {"worker": key[0], "code": key[1], "hours": op["hours"], "version": version + 1}
                out["status"] = "saved"
                done.append(op["id"])
        results.append(out)
    return {"office": list(book.values()), "applied": done, "results": results}
